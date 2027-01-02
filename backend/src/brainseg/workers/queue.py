"""Lend jobs to workers. The rules are in ADR 0008, and docs/design-models/Analysis.tla tests them.

A worker borrows a job for a minute at a time and keeps renewing the loan. Only the newest loan
may save, and only while it lasts. So a worker that crashed or slept can't spoil what came after.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import Session

from brainseg.database.connection import Database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisStatus,
    CaseRecord,
    JobRecord,
    Queue,
    Step,
)
from brainseg.storage_errors import StorageUnavailableError
from brainseg.workers.running import RunningAnalysis, lock_running

LOAN = timedelta(minutes=1)
TRIES = 3
# The steps each kind of worker does, in order.
STEPS_OF = {
    Queue.OUTLINE: (Step.CHECK_SCANS, Step.FIND_TUMOR),
    Queue.TYPE: (Step.IDENTIFY_TYPE, Step.EXPLAIN),
}
NOT_REACHED = "The queue can't be reached"
# Postgres's clock decides, so workers on two computers agree. Unlike now(), this one keeps
# moving while a database step waits for a lock.
CLOCK = func.clock_timestamp()


class LoanOverError(Exception):
    """The loan ran out, or the analysis ended. Nothing this worker did may be saved."""


@dataclass(frozen=True)
class Loan:
    """One worker's turn at one job."""

    case_id: UUID
    analysis_id: UUID
    queue: Queue
    number: int
    release: int


def add_job(session: Session, analysis_id: UUID, queue: Queue) -> None:
    """Queue a new analysis's first job. The workers hear of it once all of this is saved."""
    session.add(
        JobRecord(analysis_id=analysis_id, queue=queue, loan_number=0, added_at=datetime.now(UTC))
    )
    _announce(session, queue)


def pass_on(running: RunningAnalysis, queue: Queue) -> None:
    """Turn a finished job into the next one, for the other kind of worker."""
    job = running.job
    job.queue, job.loan_number, job.loan_ends_at = queue, 0, None
    job.added_at = datetime.now(UTC)
    _announce(running.session, queue)


def _announce(session: Session, queue: Queue) -> None:
    # Postgres delivers this only if the database step is saved.
    session.execute(select(func.pg_notify(_channel(queue), "")))


def _channel(queue: Queue) -> str:
    return f"jobs_{queue}"


class JobQueue:
    """One of the two queues, as its workers see it."""

    def __init__(self, db: Database, queue: Queue, loan: timedelta = LOAN) -> None:
        self.db = db
        self.queue = queue
        self.loan = loan

    def next_release(self) -> int | None:
        """Return the release the oldest waiting job needs, or none if no job waits."""
        with self.db.transaction(NOT_REACHED) as session:
            query = (
                select(AnalysisRecord.release)
                .join(JobRecord, JobRecord.analysis_id == AnalysisRecord.id)
                .where(JobRecord.queue == self.queue, _IS_FREE, _HAS_TRIES_LEFT)
                .order_by(JobRecord.added_at, JobRecord.analysis_id)
            )
            return session.scalar(query.limit(1))

    def borrow(self, release: int) -> Loan | None:
        """Borrow the oldest waiting job that uses this release, if there is one."""
        with self.db.transaction(NOT_REACHED) as session:
            running = self._lock_oldest(session, _HAS_TRIES_LEFT, AnalysisRecord.release == release)
            if running is None:
                return None
            first, *later = STEPS_OF[self.queue]
            running.begin(first)
            for step in later:
                running.wait_for(step)
            job = running.job
            job.loan_number += 1
            job.loan_ends_at = _time(session) + self.loan
            return Loan(running.case.id, job.analysis_id, self.queue, job.loan_number, release)

    def renew(self, loan: Loan) -> bool:
        """Start the minute of a loan again, and say whether that was still possible."""
        return self._change_loan(loan, CLOCK + self.loan)

    def hand_back(self, loan: Loan) -> bool:
        """Let another worker try at once. The try still counts."""
        return self._change_loan(loan, None)

    @contextmanager
    def save_under(self, loan: Loan) -> Iterator[RunningAnalysis]:
        """Save everything inside together, or raise LoanOverError and save nothing."""
        with self.db.transaction("The work couldn't be saved") as session:
            running = lock_running(session, loan.case_id, loan.analysis_id)
            if running is None or not _still_lasts(running.job, loan, _time(session)):
                raise LoanOverError
            yield running

    def fail_used_up(self) -> int:
        """Fail each analysis whose last try ended without a word. Return how many there were."""
        # The worker that had the last try may have crashed, and then nobody else would say so.
        failed = 0
        while self._fail_one_used_up():
            failed += 1
        return failed

    def _fail_one_used_up(self) -> bool:
        with self.db.transaction(NOT_REACHED) as session:
            running = self._lock_oldest(session, ~_HAS_TRIES_LEFT)
            if running:
                running.end(AnalysisStatus.FAILED)
            return running is not None

    @contextmanager
    def listen(self) -> Iterator[Callable[[float], None]]:
        """Hear about new jobs. Gives a way to wait for one, or for so many seconds."""
        with self._own_connection() as connection:
            connection.execute(f"LISTEN {_channel(self.queue)}")

            def wait(seconds: float) -> None:
                for _ in connection.notifies(timeout=seconds, stop_after=1):
                    pass

            yield wait

    @contextmanager
    def _own_connection(self) -> Iterator[psycopg.Connection[Any]]:
        url = self.db.engine.url
        try:
            # Not one of the shared connections, because those forget what they listened to.
            with psycopg.connect(
                host=url.host,
                port=url.port,
                user=url.username,
                password=url.password,
                dbname=url.database,
                connect_timeout=5,
                autocommit=True,
            ) as connection:
                yield connection
        except (psycopg.OperationalError, psycopg.InterfaceError) as error:
            raise StorageUnavailableError(NOT_REACHED) from error

    def _change_loan(self, loan: Loan, ends_at: object) -> bool:
        """Change when a loan ends, unless it is over. It locks only the job, and only briefly."""
        with self.db.transaction(NOT_REACHED) as session:
            changed = session.scalar(
                update(JobRecord)
                .where(
                    JobRecord.analysis_id == loan.analysis_id,
                    JobRecord.queue == loan.queue,
                    JobRecord.loan_number == loan.number,
                    JobRecord.loan_ends_at > CLOCK,
                )
                .values(loan_ends_at=ends_at)
                .returning(JobRecord.analysis_id)
            )
            return changed is not None

    def _lock_oldest(self, session: Session, *which: ColumnElement[bool]) -> RunningAnalysis | None:
        """Lock the oldest job that nobody has, of those that match."""
        oldest = (
            select(CaseRecord.id, AnalysisRecord.id)
            .join(AnalysisRecord, AnalysisRecord.case_id == CaseRecord.id)
            .join(JobRecord, JobRecord.analysis_id == AnalysisRecord.id)
            .where(JobRecord.queue == self.queue, _IS_FREE, *which)
            .order_by(JobRecord.added_at, JobRecord.analysis_id)
            .limit(1)
            # The case is locked first, as everywhere. One that is locked already is skipped, so
            # two workers never wait for each other.
            .with_for_update(of=CaseRecord, skip_locked=True)
        )
        while found := session.execute(oldest).first():
            case_id, analysis_id = found
            running = lock_running(session, case_id, analysis_id)
            # Another worker may have had it just before we got the lock. With the lock held
            # nothing can change any more, so ask again about this one job.
            if running and session.scalar(oldest.where(JobRecord.analysis_id == analysis_id)):
                return running
        return None


_IS_FREE = or_(JobRecord.loan_ends_at.is_(None), JobRecord.loan_ends_at <= CLOCK)
_HAS_TRIES_LEFT = JobRecord.loan_number < TRIES


def _still_lasts(job: JobRecord, loan: Loan, now: datetime) -> bool:
    is_newest = (job.queue, job.loan_number) == (loan.queue, loan.number)
    return is_newest and job.loan_ends_at is not None and job.loan_ends_at > now


def _time(session: Session) -> datetime:
    now: datetime = session.execute(select(CLOCK)).scalar_one()
    return now

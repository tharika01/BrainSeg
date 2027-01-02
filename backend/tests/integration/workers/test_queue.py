"""The loan rules of ADR 0008. Analysis.tla names each protection that these tests watch."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from brainseg.database.connection import Database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisStatus,
    CaseRecord,
    JobRecord,
    Queue,
    Step,
    StepRecord,
)
from brainseg.workers.queue import TRIES, JobQueue, Loan, LoanOverError, pass_on
from brainseg.workers.running import RunningAnalysis, lock_running
from tests.helpers.analyzing import saved_analyses, saved_jobs
from tests.helpers.working import let_loans_run_out

Wait = Callable[..., AnalysisRecord]


def borrow(jobs: JobQueue, release: int = 1) -> Loan:
    loan = jobs.borrow(release)
    assert loan
    return loan


def statuses(db: Database) -> dict[str, str]:
    with db.transaction("Not used") as session:
        return {step.step: step.status for step in session.scalars(select(StepRecord))}


def case_status(db: Database) -> str | None:
    with db.transaction("Not used") as session:
        return session.scalar(select(CaseRecord.status))


def test_jobs_are_taken_in_the_order_they_were_added(jobs: JobQueue, wait_in_line: Wait) -> None:
    added = [wait_in_line().id for _ in range(3)]

    assert [borrow(jobs).analysis_id for _ in added] == added
    assert jobs.borrow(1) is None


def test_a_job_waits_for_a_worker_with_its_own_release(jobs: JobQueue, wait_in_line: Wait) -> None:
    older, newer = wait_in_line(release=1), wait_in_line(release=2)

    assert jobs.next_release() == 1
    assert borrow(jobs, release=2).analysis_id == newer.id
    assert borrow(jobs, release=1).analysis_id == older.id
    assert jobs.next_release() is None


def test_workers_never_borrow_the_same_job(jobs: JobQueue, wait_in_line: Wait) -> None:
    added = {wait_in_line().id for _ in range(6)}

    with ThreadPoolExecutor(4) as workers:
        loans = list(workers.map(lambda _: jobs.borrow(1), range(12)))

    taken = [loan.analysis_id for loan in loans if loan]
    # A worker may find nothing while another holds the lock, but never a job someone has.
    assert len(taken) == len(set(taken))
    while loan := jobs.borrow(1):
        taken.append(loan.analysis_id)
    assert sorted(taken) == sorted(added)


def test_a_job_borrowed_a_moment_before_the_lock_is_left_alone(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    wait_in_line()
    real = lock_running

    def just_too_late(session: Session, case_id: UUID, analysis_id: UUID) -> RunningAnalysis | None:
        with db.transaction("Not used") as other_worker:
            soon = func.clock_timestamp() + timedelta(minutes=1)
            other_worker.execute(update(JobRecord).values(loan_number=1, loan_ends_at=soon))
        return real(session, case_id, analysis_id)

    monkeypatch.setattr("brainseg.workers.queue.lock_running", just_too_late)

    assert jobs.borrow(1) is None
    assert saved_jobs(db)[0].loan_number == 1


def test_a_case_that_is_locked_holds_up_nobody_else(
    db: Database, jobs: JobQueue, wait_in_line: Wait
) -> None:
    locked, free = wait_in_line(), wait_in_line()
    with db.transaction("Not used") as session:
        session.get(CaseRecord, locked.case_id, with_for_update=True)

        assert borrow(jobs).analysis_id == free.id


def test_borrowing_shows_the_first_step_running(
    db: Database, jobs: JobQueue, wait_in_line: Wait
) -> None:
    wait_in_line()
    loan = borrow(jobs)
    assert (statuses(db)["check_scans"], statuses(db)["find_tumor"]) == ("running", "waiting")

    with jobs.save_under(loan) as running:
        running.finish(Step.CHECK_SCANS)
        running.begin(Step.FIND_TUMOR)
    jobs.hand_back(loan)
    borrow(jobs)

    assert (statuses(db)["check_scans"], statuses(db)["find_tumor"]) == ("running", "waiting")


def test_a_loan_that_ran_out_can_save_nothing_even_if_nobody_else_has_the_job(
    db: Database, jobs: JobQueue, wait_in_line: Wait, the_analysis: Callable[[], AnalysisRecord]
) -> None:
    wait_in_line()
    loan = borrow(jobs)
    let_loans_run_out(db)

    with pytest.raises(LoanOverError), jobs.save_under(loan) as running:
        running.analysis.volume_ml = 42
    assert not jobs.renew(loan)
    assert not jobs.hand_back(loan)
    assert the_analysis().volume_ml is None


def test_only_the_newest_loan_may_save(db: Database, jobs: JobQueue, wait_in_line: Wait) -> None:
    wait_in_line()
    first = borrow(jobs)
    let_loans_run_out(db)
    second = borrow(jobs)
    assert (first.number, second.number) == (1, 2)

    with pytest.raises(LoanOverError), jobs.save_under(first):
        pass
    assert not jobs.renew(first)
    with jobs.save_under(second):
        pass


def test_a_renewed_loan_lasts_longer(db: Database, jobs: JobQueue, wait_in_line: Wait) -> None:
    wait_in_line()
    loan = borrow(jobs)
    [before] = saved_jobs(db)

    assert jobs.renew(loan)

    [after] = saved_jobs(db)
    assert before.loan_ends_at
    assert after.loan_ends_at
    assert after.loan_ends_at > before.loan_ends_at


def test_a_loan_lasts_a_minute(db: Database, jobs: JobQueue, wait_in_line: Wait) -> None:
    wait_in_line()
    borrow(jobs)
    with db.transaction("Not used") as session:
        left = session.scalar(select(JobRecord.loan_ends_at - func.clock_timestamp()))

    assert left
    assert timedelta(seconds=50) < left <= timedelta(minutes=1)


def test_passing_a_job_on_ends_the_loan_and_starts_a_new_count(
    db: Database, jobs: JobQueue, wait_in_line: Wait
) -> None:
    wait_in_line()
    loan = borrow(jobs)
    with jobs.save_under(loan) as running:
        pass_on(running, Queue.TYPE)

    with pytest.raises(LoanOverError), jobs.save_under(loan):
        pass
    assert jobs.borrow(1) is None
    typing = JobQueue(db, Queue.TYPE).borrow(1)
    assert typing
    assert (typing.number, typing.queue) == (1, Queue.TYPE)
    # Both loans have number 1. Only the queue tells them apart.
    with pytest.raises(LoanOverError), jobs.save_under(loan):
        pass


def test_a_failed_save_saves_nothing(
    jobs: JobQueue, wait_in_line: Wait, the_analysis: Callable[[], AnalysisRecord]
) -> None:
    wait_in_line()
    loan = borrow(jobs)

    def save_half() -> None:
        with jobs.save_under(loan) as running:
            running.analysis.volume_ml = 42
            running.end(AnalysisStatus.DONE)
            raise ZeroDivisionError

    with pytest.raises(ZeroDivisionError):
        save_half()

    assert (the_analysis().volume_ml, the_analysis().status) == (None, "analyzing")
    with jobs.save_under(loan):
        pass


def test_when_the_last_try_ends_without_a_word_the_case_fails(
    db: Database, jobs: JobQueue, wait_in_line: Wait, the_analysis: Callable[[], AnalysisRecord]
) -> None:
    wait_in_line()
    loans = []
    for _ in range(TRIES):
        assert jobs.fail_used_up() == 0
        loans.append(borrow(jobs))
        let_loans_run_out(db)

    assert jobs.next_release() is None
    assert jobs.borrow(1) is None
    assert jobs.fail_used_up() == 1

    assert (the_analysis().status, case_status(db)) == ("failed", "failed")
    assert statuses(db) == {
        "check_scans": "failed",
        "find_tumor": "skipped",
        "identify_type": "skipped",
        "explain": "skipped",
    }
    assert saved_jobs(db) == []
    with pytest.raises(LoanOverError), jobs.save_under(loans[-1]):
        pass


def test_a_last_try_that_still_runs_is_left_alone(
    db: Database, jobs: JobQueue, wait_in_line: Wait
) -> None:
    wait_in_line()
    for _ in range(TRIES):
        let_loans_run_out(db)
        borrow(jobs)

    assert jobs.fail_used_up() == 0
    [analysis] = saved_analyses(db)
    assert analysis.status == "analyzing"

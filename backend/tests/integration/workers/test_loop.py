"""What every worker does around its models."""

import logging
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime

import pytest
from sqlalchemy import text

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, Queue
from brainseg.releases.models import ReleaseNotReadyError
from brainseg.storage_errors import StorageUnavailableError
from brainseg.workers import loop
from brainseg.workers.loop import Worker
from brainseg.workers.queue import JobQueue, Loan
from brainseg.workers.reports import report_alive
from brainseg.workers.running import cancel_running
from tests.helpers.analyzing import saved_jobs
from tests.helpers.cases import NOBODY_LISTENS_HERE
from tests.helpers.uploading import wait_until
from tests.helpers.working import last_report

Wait = Callable[..., AnalysisRecord]


class StoppedError(BaseException):
    """Someone pressed Ctrl-C."""


def stop(*_: object) -> None:
    raise StoppedError


@contextmanager
def running(worker: Worker[str], db: Database) -> Iterator[Future[None]]:
    """Run a worker in the background, once it hears about new jobs."""
    with ThreadPoolExecutor(1) as background:
        future = background.submit(worker.run)
        wait_until(lambda: listeners(db) == 1)
        yield future


def listeners(db: Database) -> int:
    with db.transaction("Not used") as session:
        query = "SELECT count(*) FROM pg_stat_activity WHERE query LIKE 'LISTEN%'"
        return session.scalar(text(query + " AND datname = current_database()")) or 0


def wait_for_a_report(db: Database) -> None:
    before = last_report(db, Queue.OUTLINE)
    wait_until(lambda: last_report(db, Queue.OUTLINE) != before)


def test_a_worker_hears_about_a_new_job_at_once(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "LOOK_EVERY", 600)

    with running(Worker(jobs, str, stop), db) as worker:
        wait_in_line()
        with pytest.raises(StoppedError):
            worker.result(timeout=5)


def test_a_worker_also_looks_by_itself(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "LOOK_EVERY", 0.05)
    monkeypatch.setattr("brainseg.workers.queue._announce", lambda *_: None)

    with running(Worker(jobs, str, stop), db) as worker:
        wait_in_line()
        with pytest.raises(StoppedError):
            worker.result(timeout=5)


def test_a_worker_outlives_a_moment_without_postgres(
    jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = jobs.db
    jobs.db = Database(NOBODY_LISTENS_HERE)
    wait_in_line()

    def postgres_comes_back(_: float) -> None:
        jobs.db = real

    monkeypatch.setattr("brainseg.workers.loop.time.sleep", postgres_comes_back)
    with pytest.raises(StoppedError):
        Worker(jobs, str, stop).run()


def test_a_release_that_will_not_load_takes_no_jobs_and_says_why_once(
    db: Database, jobs: JobQueue, wait_in_line: Wait, caplog: pytest.LogCaptureFixture
) -> None:
    wait_in_line()
    ready: list[int] = []

    def load(release: int) -> str:
        if release not in ready:
            raise ReleaseNotReadyError("the weights are missing")
        return "models"

    done: list[str] = []
    worker = Worker(jobs, load, lambda _, __, models: done.append(models))
    assert not worker.do_next()
    assert not worker.do_next()

    assert caplog.text.count("release 1 won't load: the weights are missing") == 1
    [job] = saved_jobs(db)
    assert (job.loan_number, job.loan_ends_at) == (0, None)
    ready.append(1)
    assert worker.do_next()
    assert done == ["models"]


def test_a_worker_reports_while_it_waits_for_work_and_stops_when_it_dies(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "REPORT_EVERY", 0.02)

    with running(Worker(jobs, str, stop), db) as worker:
        wait_for_a_report(db)
        wait_in_line()
        with pytest.raises(StoppedError):
            worker.result(timeout=5)

    last = last_report(db, jobs.queue)
    time.sleep(0.1)
    assert last_report(db, jobs.queue) == last


def test_a_worker_reports_while_it_loads_models_and_while_they_run(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "REPORT_EVERY", 0.02)
    reported: list[str] = []

    def load(_: int) -> str:
        wait_for_a_report(db)
        reported.append("while loading")
        return "models"

    def work(*_: object) -> None:
        wait_for_a_report(db)
        reported.append("while running")
        stop()

    wait_in_line()
    with pytest.raises(StoppedError):
        Worker(jobs, load, work).run()

    assert reported == ["while loading", "while running"]


def test_a_worker_that_can_load_no_models_goes_silent_until_it_can(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "REPORT_EVERY", 0.02)
    monkeypatch.setattr(loop, "LOOK_EVERY", 0.02)
    tries: list[int] = []
    ready: list[int] = []

    def load(release: int) -> str:
        tries.append(release)
        if release not in ready:
            raise ReleaseNotReadyError("the weights are missing")
        return "models"

    with running(Worker(jobs, load, stop), db) as worker:
        unusable = wait_in_line(7)
        wait_until(lambda: len(tries) > 2)
        last = last_report(db, jobs.queue)
        time.sleep(0.1)
        went_silent = last_report(db, jobs.queue) == last

        # It has no reason to be silent once nobody waits for those models.
        with db.transaction("Not used") as session:
            cancel_running(session, unusable.case_id, unusable.id)
        wait_for_a_report(db)

        ready.append(7)
        wait_in_line(7)
        with pytest.raises(StoppedError):
            worker.result(timeout=5)
    assert went_silent


def test_a_worker_that_cannot_look_for_jobs_goes_silent(
    db: Database, jobs: JobQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "REPORT_EVERY", 0.01)
    monkeypatch.setattr(loop, "LOOK_EVERY", 0.05)
    seen: list[datetime | None] = []

    def refuse() -> None:
        seen.append(last_report(db, jobs.queue))
        if len(seen) == 5:
            stop()
        raise StorageUnavailableError("There are too many connections")

    monkeypatch.setattr(jobs, "listen", refuse)
    with pytest.raises(StoppedError):
        Worker(jobs, str, stop).run()

    # It reported as it started. The second look leaves room for one that was on its way.
    assert seen[0]
    assert seen[1] == seen[4]


def test_a_worker_reports_again_after_a_moment_without_postgres(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "REPORT_EVERY", 0.02)
    lost = [1, 2, 3]

    def sometimes(db: Database, queue: Queue) -> None:
        if lost:
            lost.pop()
            raise StorageUnavailableError("Postgres is away")
        report_alive(db, queue)

    monkeypatch.setattr(loop, "report_alive", sometimes)
    with running(Worker(jobs, str, stop), db) as worker:
        wait_for_a_report(db)
        wait_in_line()
        with pytest.raises(StoppedError):
            worker.result(timeout=5)


def test_models_are_loaded_once_for_each_release(jobs: JobQueue, wait_in_line: Wait) -> None:
    for release in (1, 1, 2):
        wait_in_line(release)
    loaded: list[int] = []
    used: list[str] = []

    def load(release: int) -> str:
        loaded.append(release)
        return f"models {release}"

    def work(_: JobQueue, loan: Loan, models: str) -> None:
        used.append(f"{loan.release} with {models}")

    worker = Worker(jobs, load, work)
    while len(used) < 3:
        assert worker.do_next()

    assert loaded == [1, 2]
    assert used == ["1 with models 1", "1 with models 1", "2 with models 2"]


def test_the_loan_is_renewed_while_a_model_runs(
    db: Database, jobs: JobQueue, wait_in_line: Wait, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loop, "RENEW_EVERY", 0.02)
    wait_in_line()
    renewed: list[bool] = []

    def work(*_: object) -> None:
        [first] = saved_jobs(db)
        wait_until(lambda: saved_jobs(db)[0].loan_ends_at != first.loan_ends_at)
        renewed.append(True)

    assert Worker(jobs, str, work).do_next()
    assert renewed


def test_an_error_hands_the_job_back_and_logs_no_details(
    db: Database, jobs: JobQueue, wait_in_line: Wait, caplog: pytest.LogCaptureFixture
) -> None:
    wait_in_line()

    def work(*_: object) -> None:
        raise ValueError("Jane Q Patient")

    with caplog.at_level(logging.DEBUG, logger="brainseg"):
        assert Worker(jobs, str, work).do_next()

    [job] = saved_jobs(db)
    assert (job.loan_number, job.loan_ends_at) == (1, None)
    assert "Try 1 of a job failed: ValueError at test_loop.py:" in caplog.text
    assert "Jane" not in caplog.text


def test_stopping_the_program_hands_the_job_back(
    db: Database, jobs: JobQueue, wait_in_line: Wait
) -> None:
    wait_in_line()

    with pytest.raises(StoppedError):
        Worker(jobs, str, stop).do_next()

    [job] = saved_jobs(db)
    assert (job.loan_number, job.loan_ends_at) == (1, None)


def test_losing_postgres_during_a_job_is_not_the_end(jobs: JobQueue, wait_in_line: Wait) -> None:
    wait_in_line()

    def work(queue: JobQueue, *_: object) -> None:
        queue.db = Database(NOBODY_LISTENS_HERE)
        raise OSError

    with pytest.raises(StorageUnavailableError):
        Worker(jobs, str, work).do_next()

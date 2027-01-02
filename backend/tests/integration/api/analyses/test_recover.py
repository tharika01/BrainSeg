"""Real workers in processes of their own, killed as a crash would."""

import signal
import subprocess
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from brainseg.api.scans.cleanup import clean_up
from brainseg.database.connection import Database
from brainseg.database.records import Queue, Step, StepRecord, StepStatus
from brainseg.file_store.places import OUTLINE
from brainseg.file_store.store import FileStore
from brainseg.workers.queue import LOAN, TRIES
from tests.helpers.analyzing import add_four, saved_analyses, saved_jobs, start
from tests.helpers.cases import Story
from tests.helpers.uploading import make_older, wait_until
from tests.helpers.worker_process import (
    ENDLESS,
    QUICK,
    models_run_by,
    run_until_it_dies,
    worker_process,
)
from tests.helpers.working import (
    last_report,
    let_reports_age,
    outline_worker,
    report_from,
    sure,
    type_models,
    type_worker,
)

scenarios("recover.feature")

# Long enough to do the work in, and short enough to wait for.
SHORT_LOAN = timedelta(seconds=2)

Running = list[subprocess.Popen[bytes]]
StartWorker = Callable[..., None]


@pytest.fixture
def running() -> Running:
    """Return the worker programs this scenario has started."""
    return []


@pytest.fixture
def start_worker(db: Database, files: FileStore, running: Running) -> Iterator[StartWorker]:
    """Return a way to start an outline worker. Each is stopped after the scenario."""
    with ExitStack() as programs:

        def start_one(what: str, loan: timedelta = SHORT_LOAN) -> None:
            before = last_report(db, Queue.OUTLINE)
            program = worker_process(db, files, what, Queue.OUTLINE, loan)
            running.append(programs.enter_context(program))
            wait_until(lambda: last_report(db, Queue.OUTLINE) != before)

        yield start_one


@given("an outline worker is running")
@when("an outline worker starts")
def one_runs(start_worker: StartWorker) -> None:
    start_worker(ENDLESS)


@given("two outline workers are running")
def two_run(start_worker: StartWorker) -> None:
    # Nobody crashes here, so a slow computer must not end a loan early.
    start_worker(QUICK, LOAN)
    start_worker(QUICK, LOAN)


@given("another case is being analyzed")
def another_case(api: TestClient, db: Database) -> None:
    case_id = api.post("/api/cases").json()["id"]
    add_four(api, case_id)
    assert start(api, case_id) == (202, None)
    wait_until(lambda: saved_jobs(db)[0].loan_number == 1)


def model_runs(db: Database) -> bool:
    with db.transaction("Not used") as session:
        finding = select(StepRecord).filter_by(step=Step.FIND_TUMOR, status=StepStatus.RUNNING)
        return session.scalar(finding) is not None


@when("the worker is killed while its model runs")
def killed(db: Database, running: Running) -> None:
    wait_until(lambda: model_runs(db))
    running[-1].send_signal(signal.SIGKILL)
    running[-1].wait(timeout=10)


@when("a minute passes")
def minute_passes(db: Database) -> None:
    let_reports_age(db, seconds=61)


@when("the model has been running for a minute")
def long_step(db: Database) -> None:
    wait_until(lambda: model_runs(db))
    let_reports_age(db, seconds=61)
    aged = last_report(db, Queue.OUTLINE)
    wait_until(lambda: last_report(db, Queue.OUTLINE) != aged)


@when(parsers.parse("only the {queue} worker reports"))
def only_one_reports(db: Database, queue: str) -> None:
    report_from(db, Queue(queue))


@when(parsers.re(r"the (?P<queue>outline|type) worker is killed (?P<moment>[^,]+)"))
def killed_at(db: Database, files: FileStore, queue: str, moment: str) -> None:
    run_until_it_dies(moment, db, files, Queue(queue), SHORT_LOAN)


@when("the outline worker is killed while the model runs, 3 times")
def killed_every_time(db: Database, files: FileStore) -> None:
    for number in range(1, TRIES + 1):
        killed_at(db, files, "outline", "while the model runs")
        assert saved_jobs(db)[0].loan_number == number


@when("other workers do every job they can")
def others_carry_on(db: Database, files: FileStore) -> None:
    answer = sure("glioblastoma")
    outlining = outline_worker(db, files)
    typing = type_worker(db, files, type_models(answer, answer))

    def all_done() -> bool:
        outlining.do_next()
        typing.do_next()
        return not saved_jobs(db)

    # They find nothing until the loan of the one that crashed has run out.
    wait_until(all_done)


@when("the daily cleanup runs a day after the crash")
def cleanup(db: Database, files: FileStore) -> None:
    make_older(files, hours=25)
    clean_up(db, files)


@given(parsers.parse("{number:d} more cases with four good scans"))
def more_cases(api: TestClient, number: int) -> None:
    for _ in range(number):
        add_four(api, api.post("/api/cases").json()["id"])


@when("I press Start analysis on all of them")
def start_all(api: TestClient) -> None:
    for case in api.get("/api/cases").json()["cases"]:
        assert start(api, case["id"]) == (202, None)


@then("every case is outlined once, and both workers helped")
def cleared_together(db: Database, files: FileStore) -> None:
    wait_until(lambda: {job.queue for job in saved_jobs(db)} == {"type"})
    runs = models_run_by(files)
    assert len(runs) == len(saved_analyses(db)) == 6
    assert len(set(runs)) == 2
    assert len(list(files.saved.rglob(OUTLINE))) == 6


@then("the analysis service is responding")
@then("the analysis service is responding, because that was just now")
@then("the analysis service is responding, because the case needs no worker")
def is_responding(story: Story) -> None:
    assert story.reply.json()["analysis"]["service_responding"] is True


@then("the analysis service isn't responding")
def is_not_responding(story: Story) -> None:
    case = story.reply.json()
    assert (case["status"], case["analysis"]["service_responding"]) == ("analyzing", False)

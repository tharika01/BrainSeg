"""The outline worker on real files, with a stand-in for its model."""

import logging
import signal
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, AnalysisScanRecord, Queue, ScanType
from brainseg.file_store.places import OUTLINE
from brainseg.file_store.store import FileStore
from brainseg.scan_files.hospital_scans import Outline, Volume
from brainseg.scan_files.intake import read_back
from brainseg.workers import outline_worker as real
from brainseg.workers.queue import JobQueue
from tests.helpers.analyzing import add_four, saved_analyses, saved_jobs, start, use_release
from tests.helpers.made_up_scans import AFFINE, ball, packed, scan_bytes
from tests.helpers.uploading import TYPES, saved_files, wait_until
from tests.helpers.worker_process import worker_process
from tests.helpers.working import doing_first, let_loans_run_out, outline_worker, small_tumor


@pytest.fixture
def started(api: TestClient, db: Database) -> str:
    """Return a case that waits for the outline worker."""
    case_id = str(api.post("/api/cases").json()["id"])
    add_four(api, case_id)
    use_release(db, 1)
    assert start(api, case_id) == (202, None)
    return case_id


@pytest.mark.usefixtures("started")
def test_the_model_gets_the_scans_in_the_order_it_was_trained_on(
    db: Database, files: FileStore
) -> None:
    given: list[Volume] = []

    def find_tumor(volumes: Volume) -> Outline:
        given.append(volumes)
        return small_tumor(volumes)

    outline_worker(db, files, find_tumor).do_next()

    # The made-up scan in slot number n is n brighter at this point.
    brightness = [float(volume[120, 120, 77]) - 120 for volume in given[0]]
    assert [TYPES[int(place)] for place in brightness] == ["t1_contrast", "t1", "t2", "flair"]
    assert given[0].dtype == np.float32


@pytest.mark.usefixtures("started")
def test_no_database_step_is_open_while_the_model_runs(db: Database, files: FileStore) -> None:
    in_use: list[int] = []
    model = doing_first(lambda: in_use.append(db.engine.pool.checkedout()))  # type: ignore[attr-defined]  # SQLAlchemy's base pool doesn't declare it

    outline_worker(db, files, model).do_next()

    assert in_use == [0]


@pytest.mark.usefixtures("started")
def test_an_outline_that_comes_too_late_is_deleted(
    db: Database, files: FileStore, caplog: pytest.LogCaptureFixture
) -> None:
    before = saved_files(files)
    model = doing_first(lambda: let_loans_run_out(db))

    with caplog.at_level(logging.INFO):
        assert outline_worker(db, files, model).do_next()

    [analysis] = saved_analyses(db)
    assert (analysis.outline_id, analysis.volume_ml) == (None, None)
    assert saved_files(files) == before
    assert "came too late" in caplog.text
    # The job is still there for the next worker.
    assert outline_worker(db, files).do_next()
    assert saved_analyses(db)[0].outline_id


@pytest.mark.usefixtures("started")
def test_when_the_record_may_have_been_saved_the_outline_stays(
    db: Database, files: FileStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError

    monkeypatch.setattr(real, "pass_on", fail)
    outline_worker(db, files).do_next()

    assert saved_analyses(db)[0].outline_id is None
    assert len(list(files.saved.rglob(OUTLINE))) == 1


@pytest.mark.usefixtures("started")
def test_two_workers_never_outline_the_same_case(db: Database, files: FileStore) -> None:
    runs: list[str] = []
    workers = [outline_worker(db, files, doing_first(lambda: runs.append("run"))) for _ in "ab"]

    with ThreadPoolExecutor(2) as programs:
        list(programs.map(lambda worker: worker.do_next(), workers))

    assert runs == ["run"]


@pytest.mark.usefixtures("started")
def test_a_disk_that_cannot_be_read_is_tried_again(
    db: Database, files: FileStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object) -> bytes:
        raise PermissionError

    with monkeypatch.context() as broken:
        broken.setattr(FileStore, "read", refuse)
        outline_worker(db, files).do_next()
    assert saved_analyses(db)[0].status == "analyzing"

    outline_worker(db, files).do_next()
    assert saved_analyses(db)[0].volume_ml == 6


@pytest.mark.usefixtures("started")
def test_scans_that_do_not_line_up_are_never_given_to_the_model(
    db: Database, files: FileStore, caplog: pytest.LogCaptureFixture
) -> None:
    # Start checks this too. Here the file and its record agree, but sit 5 mm to one side.
    moved = AFFINE.copy()
    moved[0, 3] += 5
    content = packed(scan_bytes(ball(), moved))
    [t2] = files.saved.rglob("*_t2.nii.gz")
    t2.write_bytes(content)
    with db.transaction("Not used") as session:
        session.execute(
            update(AnalysisScanRecord)
            .where(AnalysisScanRecord.scan_type == ScanType.T2)
            .values(fingerprint=read_back(content).fingerprint)
        )

    outline_worker(db, files).do_next()

    assert saved_analyses(db)[0].status == "failed"
    assert "The scans don't line up" in caplog.text


def test_the_logs_name_no_case_and_no_file(
    db: Database, files: FileStore, started: str, caplog: pytest.LogCaptureFixture
) -> None:
    [t1] = files.saved.rglob("*_t1.nii.gz")
    t1.unlink()

    with caplog.at_level(logging.DEBUG, logger="brainseg"):
        outline_worker(db, files).do_next()

    assert "failed at Check scans: The t1 file is missing" in caplog.text
    assert started[:6] not in caplog.text
    assert str(files.root) not in caplog.text


@pytest.mark.usefixtures("started")
@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM])
def test_stopping_the_program_lets_the_next_one_start_at_once(
    db: Database,
    files: FileStore,
    the_analysis: Callable[[], AnalysisRecord],
    how: signal.Signals,
) -> None:
    with worker_process(db, files) as program:
        wait_until(lambda: saved_jobs(db)[0].loan_number == 1)
        program.send_signal(how)
        assert program.wait(timeout=10) == 0

    [job] = saved_jobs(db)
    assert (job.loan_number, job.loan_ends_at) == (1, None)
    assert the_analysis().status == "analyzing"


def test_the_real_program_serves_the_outline_queue(
    db: Database, files: FileStore, wait_in_line: Callable[..., AnalysisRecord]
) -> None:
    worker = real.outline_worker(db, files)
    assert isinstance(worker.jobs, JobQueue)
    assert worker.jobs.queue == Queue.OUTLINE

    # Only release 0 exists until issue #62, so the worker leaves this job alone.
    wait_in_line(release=7)
    assert not worker.do_next()
    assert saved_jobs(db)[0].loan_number == 0

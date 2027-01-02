"""The type worker on real files, with stand-ins for its models."""

import logging
from collections.abc import Callable
from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, Queue
from brainseg.file_store.places import OUTLINE
from brainseg.file_store.store import FileStore
from brainseg.releases.decision import Confidences
from brainseg.releases.models import TypeModels
from brainseg.scan_files.hospital_scans import Outline, Volume
from brainseg.workers import type_worker as real
from tests.helpers.analyzing import add_four, saved_jobs, start, use_release
from tests.helpers.uploading import TYPES
from tests.helpers.working import (
    MARKED,
    answering,
    let_loans_run_out,
    outline_worker,
    sure,
    type_models,
    type_worker,
)

SURE = type_models(sure("glioblastoma"), sure("glioblastoma"))


@pytest.fixture
def outlined(api: TestClient, db: Database, files: FileStore) -> str:
    """Return a case that waits for the type worker."""
    case_id = str(api.post("/api/cases").json()["id"])
    add_four(api, case_id)
    use_release(db, 1)
    assert start(api, case_id) == (202, None)
    assert outline_worker(db, files).do_next()
    return case_id


def doing(act: Callable[[], object]) -> TypeModels:
    return replace(SURE, densenet=answering(sure("glioblastoma"), act))


@pytest.mark.usefixtures("outlined")
def test_both_models_get_the_scans_in_order_and_the_outline(db: Database, files: FileStore) -> None:
    given: list[tuple[Volume, Outline]] = []

    def identify(volumes: Volume, outline: Outline) -> Confidences:
        given.append((volumes, outline))
        return sure("glioblastoma")

    type_worker(db, files, replace(SURE, radiomics=identify, densenet=identify)).do_next()

    assert len(given) == 2
    for volumes, outline in given:
        # The made-up scan in slot number n is n brighter at this point.
        slots = [TYPES[int(volume[120, 120, 77]) - 120] for volume in volumes]
        assert slots == ["t1_contrast", "t1", "t2", "flair"]
        assert outline.dtype == np.bool_
        assert outline[MARKED].all()
        assert outline.sum() == 6000


@pytest.mark.usefixtures("outlined")
def test_no_database_step_is_open_while_the_models_run(db: Database, files: FileStore) -> None:
    in_use: list[int] = []
    models = doing(lambda: in_use.append(db.engine.pool.checkedout()))  # type: ignore[attr-defined]  # SQLAlchemy's base pool doesn't declare it

    type_worker(db, files, models).do_next()

    assert in_use == [0]


@pytest.mark.usefixtures("outlined")
def test_answers_that_come_too_late_are_not_saved(
    db: Database, files: FileStore, the_analysis: Callable[[], AnalysisRecord]
) -> None:
    type_worker(db, files, doing(lambda: let_loans_run_out(db))).do_next()

    analysis = the_analysis()
    assert (analysis.status, analysis.model_answers, analysis.result) == ("analyzing", None, None)
    # The job is still there for the next worker.
    assert type_worker(db, files, SURE).do_next()
    assert the_analysis().result == "glioblastoma"


@pytest.mark.usefixtures("outlined")
def test_a_new_try_forgets_the_answers_of_the_one_before(
    db: Database,
    files: FileStore,
    the_analysis: Callable[[], AnalysisRecord],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object) -> str:
        raise RuntimeError

    with monkeypatch.context() as broken:
        broken.setattr(real, "explain", fail)
        type_worker(db, files, SURE).do_next()
    assert the_analysis().model_answers

    seen: list[object] = []
    type_worker(db, files, doing(lambda: seen.append(the_analysis().model_answers))).do_next()

    assert seen == [None]
    assert the_analysis().status == "done"


@pytest.mark.usefixtures("outlined")
def test_a_model_that_answers_with_no_number_never_names_a_type(
    db: Database, files: FileStore, the_analysis: Callable[[], AnalysisRecord]
) -> None:
    broken = sure("glioblastoma", float("nan"))
    worker = type_worker(db, files, type_models(broken, broken))
    while worker.do_next():
        pass

    assert (the_analysis().status, the_analysis().result) == ("failed", None)


def test_the_logs_name_no_case_and_no_file(
    db: Database, files: FileStore, outlined: str, caplog: pytest.LogCaptureFixture
) -> None:
    [outline] = files.saved.rglob(OUTLINE)
    outline.unlink()

    with caplog.at_level(logging.DEBUG, logger="brainseg"):
        type_worker(db, files, SURE).do_next()

    assert "failed at Identify type: The outline file is missing" in caplog.text
    assert outlined[:6] not in caplog.text
    assert str(files.root) not in caplog.text


@pytest.mark.usefixtures("outlined")
def test_the_real_program_serves_the_type_queue(db: Database, files: FileStore) -> None:
    worker = real.type_worker(db, files)
    assert worker.jobs.queue == Queue.TYPE

    # Only release 0 exists until issue #62, so the worker leaves this job alone.
    assert not worker.do_next()
    assert saved_jobs(db)[0].loan_number == 0

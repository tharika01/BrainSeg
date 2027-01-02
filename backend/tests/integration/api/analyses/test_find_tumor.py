from pathlib import Path
from uuid import UUID, uuid4

import numpy as np
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.api.scans.cleanup import clean_up
from brainseg.database.connection import Database
from brainseg.file_store.places import OUTLINE, outline_folder
from brainseg.file_store.store import FileStore
from brainseg.scan_files.nifti import load_image
from tests.helpers.analyzing import saved_analyses, saved_jobs
from tests.helpers.cases import Story
from tests.helpers.made_up_scans import AFFINE, FULL_SIZE
from tests.helpers.uploading import good_scan, make_older, saved_files
from tests.helpers.working import (
    MARKED,
    doing_first,
    failing,
    outline_worker,
)
from tests.integration.api.analyses.conftest import Model

scenarios("find_tumor.feature")


@given(parsers.re(r"the model fails (?P<times>\d+) times?"))
def model_fails(model: Model, times: str) -> None:
    model.find_tumor = failing(int(times))


def t2_file(files: FileStore) -> Path:
    [file] = files.saved.rglob("*_t2.nii.gz")
    return file


@given("the T2 file is missing")
def t2_missing(files: FileStore) -> None:
    t2_file(files).unlink()


@given("the T2 file is cut off")
def t2_cut_off(files: FileStore) -> None:
    t2_file(files).write_bytes(t2_file(files).read_bytes()[:-100])


@given("the T2 file is replaced by another one")
def t2_replaced(files: FileStore) -> None:
    t2_file(files).write_bytes(good_scan(9))


@when("the outline worker does every job it can")
def every_job(db: Database, files: FileStore, model: Model) -> None:
    worker = outline_worker(db, files, model.find_tumor)
    while worker.do_next():
        pass


@when("the outline worker does its next job and I look at the case meanwhile")
def look_meanwhile(
    api: TestClient, db: Database, files: FileStore, story: Story, model: Model
) -> None:
    def look() -> None:
        story.replies.append(api.get(f"/api/cases/{story.case_id}"))

    assert outline_worker(db, files, doing_first(look, model.find_tumor)).do_next()


@when("another outline is left behind without a record")
def left_behind(files: FileStore, story: Story) -> None:
    with files.workspace() as workspace:
        finished = workspace / "outline"
        finished.mkdir()
        (finished / OUTLINE).write_bytes(b"made up")
        files.save(outline_folder(UUID(story.case_id), uuid4()), finished)


@when("the daily cleanup runs a day later")
def cleanup_later(db: Database, files: FileStore) -> None:
    assert clean_up(db, files) == 0, "An outline this new may be about to get its record"
    make_older(files, hours=25)
    assert clean_up(db, files) == 1


@then(parsers.parse("the page can say the outline is {size:d} ml"))
def outline_size(story: Story, size: int) -> None:
    case = story.reply.json()
    assert (case["status"], case["analysis"]["volume_ml"]) == ("analyzing", size)
    assert (case["analysis"]["result"], case["analysis"]["finished_at"]) == (None, None)


@then("the outline covers the same grid as the scans")
def same_grid(db: Database, files: FileStore, story: Story) -> None:
    [analysis] = saved_analyses(db)
    assert analysis.outline_id
    saved = load_image(
        files.saved / outline_folder(UUID(story.case_id), analysis.outline_id) / OUTLINE
    )
    values = np.asarray(saved.dataobj)
    assert values.shape == FULL_SIZE
    assert np.array_equal(saved.affine, AFFINE)
    assert set(np.unique(values)) == {0, 1}
    assert values[MARKED].all()
    assert values.sum() == 6000


@then("the type worker has one job waiting")
def type_job(db: Database) -> None:
    [analysis] = saved_analyses(db)
    [job] = saved_jobs(db)
    assert (job.analysis_id, job.queue) == (analysis.id, "type")
    assert (job.loan_number, job.loan_ends_at) == (0, None)


@then("only the recorded outline and the four scans are kept")
def only_recorded(db: Database, files: FileStore, story: Story) -> None:
    [analysis] = saved_analyses(db)
    scans = {str(scan["id"]) for scan in story.replies[0].json()["scans"]}
    assert {file.parent.name for file in saved_files(files)} == {str(analysis.outline_id), *scans}

"""The words every scenario about an analysis can use."""

from dataclasses import dataclass
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when
from sqlalchemy import func, select

from brainseg.database.connection import Database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisScanRecord,
    CaseRecord,
    JobRecord,
    Queue,
    ScanRecord,
    StepRecord,
)
from brainseg.file_store.places import OUTLINE, case_folder
from brainseg.file_store.store import FileStore
from brainseg.releases.models import FindTumor
from tests.helpers.analyzing import add_four, saved_analyses, saved_jobs, use_release
from tests.helpers.cases import Story
from tests.helpers.uploading import saved_files
from tests.helpers.working import no_tumor, outline_worker, report_from, small_tumor
from tests.integration.api.conftest import blank_case


@given(parsers.parse("release {release:d} is in use"))
@when(parsers.parse("release {release:d} comes into use"))
def release_in_use(db: Database, release: int) -> None:
    use_release(db, release)


@given("both workers are running")
def both_report(db: Database) -> None:
    report_from(db, *Queue)


@given("I have a case with four good scans")
def ready_case(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    add_four(api, story.case_id)


@when("I press Start analysis")
def press_start(api: TestClient, story: Story) -> None:
    story.replies.append(api.post(f"/api/cases/{story.case_id}/analyze"))


@dataclass
class Model:
    """The stand-in this scenario's worker is given."""

    find_tumor: FindTumor = small_tumor


@pytest.fixture
def model() -> Model:
    return Model()


@given("I pressed Start analysis")
def pressed_start(api: TestClient, story: Story) -> None:
    press_start(api, story)
    assert story.reply.status_code == 202


@given("the model outlines nothing")
def outlines_nothing(model: Model) -> None:
    model.find_tumor = no_tumor


@when("the outline worker does its next job")
def next_job(db: Database, files: FileStore, model: Model) -> None:
    assert outline_worker(db, files, model.find_tumor).do_next()


@when("I cancel the analysis")
def cancel(api: TestClient, story: Story) -> None:
    story.replies.append(api.post(f"/api/cases/{story.case_id}/cancel"))


@when("I delete the case")
def delete_it(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}").status_code == 204


@then(parsers.re(r"the steps (?:are|were) (?P<statuses>.+)"))
def steps_are(story: Story, statuses: str) -> None:
    steps = story.reply.json()["analysis"]["steps"]
    assert [step["status"] for step in steps] == statuses.replace(" and ", ", ").split(", ")


@then("the case is cancelled")
def is_cancelled(api: TestClient, story: Story) -> None:
    assert story.reply.status_code == 200
    case = story.reply.json()
    assert case["status"] == "cancelled"
    assert case["analysis"]["finished_at"]
    assert (case["analysis"]["result"], case["analysis"]["explanation"]) == (None, None)
    assert api.get(f"/api/cases/{story.case_id}").json() == case


@then("the case has failed")
def has_failed(api: TestClient, story: Story) -> None:
    case = story.reply.json()
    assert case["status"] == "failed"
    assert case["analysis"]["finished_at"]
    failed = [step["step"] for step in case["analysis"]["steps"] if step["status"] == "failed"]
    [row] = api.get("/api/cases").json()["cases"]
    assert [row["current_step"]] == failed


@then("the case is done, with no tumor region detected")
def nothing_found(api: TestClient, story: Story) -> None:
    case = story.reply.json()
    analysis = case["analysis"]
    assert (case["status"], analysis["result"]) == ("done", "no_tumor_detected")
    assert analysis["explanation"] == (
        "We skipped Identify type, because there was no outline to study."
    )
    assert analysis["finished_at"]
    assert (analysis["volume_ml"], analysis["confidence"]) == (None, None)
    [row] = api.get("/api/cases").json()["cases"]
    assert (row["status"], row["result"]) == ("done", "no_tumor_detected")


@then("no job is left")
def no_job(db: Database) -> None:
    assert saved_jobs(db) == []


@then("no outline is kept")
def no_outline(files: FileStore) -> None:
    assert not list(files.root.rglob(OUTLINE))


@then(parsers.parse("the page can say the outline is {size:d} ml"))
def outline_size(story: Story, size: int) -> None:
    case = story.reply.json()
    assert (case["status"], case["analysis"]["volume_ml"]) == ("analyzing", size)
    assert (case["analysis"]["result"], case["analysis"]["finished_at"]) == (None, None)


@then("only the recorded outline and the four scans are kept")
def only_recorded(db: Database, files: FileStore, story: Story) -> None:
    [analysis] = saved_analyses(db)
    scans = {str(scan["id"]) for scan in story.replies[0].json()["scans"]}
    assert {file.parent.name for file in saved_files(files)} == {str(analysis.outline_id), *scans}


@then("nothing about it is left")
def nothing_left(db: Database, files: FileStore, story: Story) -> None:
    tables = (CaseRecord, ScanRecord, AnalysisRecord, AnalysisScanRecord, StepRecord, JobRecord)
    with db.transaction("Not used") as session:
        for table in tables:
            assert session.scalar(select(func.count()).select_from(table)) == 0
    assert not (files.saved / case_folder(UUID(story.case_id))).exists()


@pytest.fixture
def ready(api: TestClient, case_id: str) -> str:
    """Return a case that only needs a release to start."""
    add_four(api, case_id)
    return case_id

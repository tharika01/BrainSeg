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
    ScanRecord,
    StepRecord,
)
from brainseg.file_store.places import OUTLINE, case_folder
from brainseg.file_store.store import FileStore
from brainseg.releases.models import FindTumor
from tests.helpers.analyzing import add_four, saved_jobs, use_release
from tests.helpers.cases import Story
from tests.helpers.working import no_tumor, outline_worker, small_tumor
from tests.integration.api.conftest import blank_case


@given(parsers.parse("release {release:d} is in use"))
@when(parsers.parse("release {release:d} comes into use"))
def release_in_use(db: Database, release: int) -> None:
    use_release(db, release)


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

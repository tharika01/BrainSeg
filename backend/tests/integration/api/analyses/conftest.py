"""The words every scenario about an analysis can use."""

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when

from brainseg.database.connection import Database
from tests.helpers.analyzing import add_four, saved_jobs, use_release
from tests.helpers.cases import Story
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


@given("I pressed Start analysis")
def pressed_start(api: TestClient, story: Story) -> None:
    press_start(api, story)
    assert story.reply.status_code == 202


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


@then("no job is left")
def no_job(db: Database) -> None:
    assert saved_jobs(db) == []


@pytest.fixture
def ready(api: TestClient, case_id: str) -> str:
    """Return a case that only needs a release to start."""
    add_four(api, case_id)
    return case_id

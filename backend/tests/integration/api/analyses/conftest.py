"""The words every scenario about an analysis can use."""

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, when

from brainseg.database.connection import Database
from tests.helpers.analyzing import add_four, use_release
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


@pytest.fixture
def ready(api: TestClient, case_id: str) -> str:
    """Return a case that only needs a release to start."""
    add_four(api, case_id)
    return case_id

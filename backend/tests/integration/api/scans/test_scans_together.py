"""Scans that were saved but can't be used together."""

from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.database.connection import Database
from tests.helpers.cases import Story
from tests.helpers.made_up_scans import AFFINE, ball, packed, scan_bytes
from tests.helpers.uploading import add, good_scan, saved_scans

scenarios("scans_together.feature")


def add_scan(api: TestClient, story: Story, scan_type: str, content: bytes) -> None:
    assert add(api, story.case_id, scan_type, content).status_code == 200


@given("I added a T2 scan that lines up")
def add_t2(api: TestClient, story: Story) -> None:
    add_scan(api, story, "t2", good_scan(2))


@given("I added a FLAIR scan that sits somewhere else")
@when("I add a FLAIR scan that sits somewhere else")
def add_moved(api: TestClient, story: Story) -> None:
    moved = AFFINE.copy()
    moved[0, 3] = 12
    add_scan(api, story, "flair", scan_bytes(ball(3), moved))


@given("I added the same scan as T2, compressed differently")
@when("I add the same scan as T2, compressed differently")
def add_again(api: TestClient, story: Story) -> None:
    add_scan(api, story, "t2", packed(scan_bytes(ball()), name="another name.nii", level=6))


@when("I replace the FLAIR scan with one that lines up")
def replace_flair(api: TestClient, story: Story) -> None:
    add_scan(api, story, "flair", good_scan(3))


@when("I remove the T2 scan")
def remove_t2(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}/scans/t2").status_code == 204


@then(parsers.parse('the case says "{message}"'))
def says(api: TestClient, story: Story, message: str) -> None:
    problems = api.get(f"/api/cases/{story.case_id}").json()["scan_problems"]
    assert [problem["message"] for problem in problems] == [message]


@then("the case has no problems")
def no_problems(api: TestClient, story: Story) -> None:
    assert api.get(f"/api/cases/{story.case_id}").json()["scan_problems"] == []


@then(parsers.parse("all {number:d} scans are kept"))
def all_kept(db: Database, number: int) -> None:
    assert len(saved_scans(db)) == number

"""The words every scenario about cases can use."""

from dataclasses import dataclass, field
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when
from sqlalchemy import func, select, update

from brainseg.cases.records import CaseRecord
from brainseg.database import Database, database
from brainseg.main import app

NOBODY_LISTENS_HERE = "postgresql+psycopg://brainseg:brainseg@127.0.0.1:1/brainseg"


@dataclass
class Story:
    """What has happened so far in one scenario."""

    case_id: str = ""
    replies: list[httpx2.Response] = field(default_factory=list)

    @property
    def reply(self) -> httpx2.Response:
        """The latest reply."""
        return self.replies[-1]


def change_case(db: Database, case_id: str, **values: object) -> None:
    """Change a saved case directly, for states the API can't reach yet."""
    with db.transaction("The test database can't be used") as session:
        session.execute(update(CaseRecord).where(CaseRecord.id == case_id).values(values))


def count_cases(db: Database) -> int:
    with db.transaction("The test database can't be used") as session:
        return session.scalar(select(func.count()).select_from(CaseRecord)) or 0


@pytest.fixture
def story() -> Story:
    return Story()


@given("I have a blank case")
@given("I pressed New case but the reply never arrived")
def blank_case(api: TestClient, story: Story) -> None:
    story.case_id = api.post("/api/cases").json()["id"]


@given("I have a case I have already used")
def used_case(api: TestClient, db: Database, story: Story) -> None:
    blank_case(api, story)
    change_case(db, story.case_id, is_blank=False)


@given("Postgres is down")
def postgres_is_down(api: TestClient) -> None:
    del api  # Named so that the real database is set first, and this replaces it
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)


@when("I press New case")
@when("I try again")
def press_new_case(api: TestClient, story: Story) -> None:
    story.replies.append(api.post("/api/cases"))


@when("I open it again later")
def open_it(api: TestClient, story: Story) -> None:
    story.replies.append(api.get(f"/api/cases/{story.case_id}"))


@when("I open a case that no longer exists")
def open_missing_case(api: TestClient, story: Story) -> None:
    story.replies.append(api.get(f"/api/cases/{uuid4()}"))


@then("a new case is made")
def new_case_made(story: Story) -> None:
    assert story.reply.status_code == 201
    assert story.reply.json()["id"] != story.case_id


@then("the same case opens")
@then("the case from the first try opens")
def same_case(story: Story) -> None:
    assert story.reply.status_code == 200
    assert story.reply.json()["id"] == story.case_id


@then(parsers.re(r"I have (?P<number>\d+) cases?"))
def have_cases(db: Database, number: str) -> None:
    assert count_cases(db) == int(number)


@then(parsers.parse('I am told "{message}"'))
def told(story: Story, message: str) -> None:
    assert story.reply.status_code >= 400
    assert story.reply.json()["message"] == message

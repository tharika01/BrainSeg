from collections.abc import Sequence
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from brainseg.api.main import app
from brainseg.database.connection import Database, database
from brainseg.database.records import CaseRecord
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case, save_cases

scenarios("list.feature")


def ids_in(story: Story) -> list[str]:
    return [case["id"] for reply in story.replies for case in reply.json()["cases"]]


@given(parsers.re(r"I have (?P<number>\d+) cases?"), target_fixture="my_cases")
def my_cases(db: Database, number: str) -> Sequence[str]:
    return save_cases(db, int(number))


@given(parsers.parse("someone else has {number:d} cases"))
def their_cases(db: Database, number: int) -> None:
    save_cases(db, number, owner=uuid4())


@when("I look at my cases")
def look(api: TestClient, story: Story) -> None:
    story.replies.append(api.get("/api/cases"))


@when(parsers.parse("I look at page {page:d}"))
def look_at_page(api: TestClient, story: Story, page: int) -> None:
    story.replies.append(api.get(f"/api/cases?page={page}"))


@when("I look at every page")
def look_at_every_page(api: TestClient, story: Story) -> None:
    for page in (1, 2, 3):
        look_at_page(api, story, page)


@then("I see no cases")
def see_none(story: Story) -> None:
    assert story.reply.status_code == 200
    assert story.reply.json()["cases"] == []


@then(parsers.re(r"I see (?P<number>\d+) cases?, the newest first"))
def see_newest_first(story: Story, my_cases: Sequence[str], number: str) -> None:
    assert ids_in(story) == my_cases[::-1]
    assert story.reply.json()["total_cases"] == int(number)


@then("the pages hold 10, 10 and 3")
def page_lengths(story: Story) -> None:
    assert [len(reply.json()["cases"]) for reply in story.replies] == [10, 10, 3]


@then("each case appears once")
def each_once(story: Story, my_cases: Sequence[str]) -> None:
    assert ids_in(story) == my_cases[::-1]


@then(parsers.parse("there are {number:d} pages"))
def page_count(story: Story, number: int) -> None:
    assert story.reply.json()["total_pages"] == number


def test_cases_made_at_the_same_moment_keep_their_order(api: TestClient, db: Database) -> None:
    made = save_cases(db, 23)
    with db.transaction("Not used") as session:
        session.execute(update(CaseRecord).values(created_at="2027-01-01T10:00:00Z"))

    shown = [
        case["id"]
        for page in (1, 2, 3)
        for case in api.get(f"/api/cases?page={page}").json()["cases"]
    ]

    assert shown == sorted(made, reverse=True)


def test_a_row_holds_only_what_the_list_shows(api: TestClient, db: Database) -> None:
    (case_id,) = save_cases(db, 1)
    change_case(db, case_id, status="analyzing")

    (row,) = api.get("/api/cases").json()["cases"]

    assert row == {
        "id": case_id,
        "name": f"case-{case_id[:6]}",
        "status": "analyzing",
        "created_at": "2027-01-01T00:00:00Z",
        "scan_count": 0,
        "preview_url": None,
        "current_step": None,
        "result": None,
    }


@pytest.mark.parametrize("page", ["0", "-1", "two", "1.5", ""])
def test_a_page_that_is_not_a_page_number_is_refused(api: TestClient, page: str) -> None:
    reply = api.get(f"/api/cases?page={page}")

    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_an_absurdly_high_page_is_only_past_the_end(api: TestClient, db: Database) -> None:
    save_cases(db, 1)

    reply = api.get(f"/api/cases?page={10**30}")

    assert (reply.status_code, reply.json()["total_cases"]) == (200, 1)


def test_without_postgres_the_list_says_it_could_not_load(api: TestClient) -> None:
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)

    reply = api.get("/api/cases")

    assert reply.status_code == 503
    assert reply.json() == {
        "code": "storage_unavailable",
        "message": "We couldn't load your cases. Please try again.",
    }


def test_the_rows_and_the_total_agree_when_a_case_goes_meanwhile(
    api: TestClient, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone, _ = save_cases(db, 2)
    scalar = Session.scalar

    def delete_after_counting(session: Session, *given: Any, **named: Any) -> Any:  # noqa: ANN401
        total = scalar(session, *given, **named)
        with db.engine.begin() as other_tab:
            other_tab.execute(delete(CaseRecord).where(CaseRecord.id == gone))
        return total

    monkeypatch.setattr(Session, "scalar", delete_after_counting)
    listed = api.get("/api/cases").json()

    assert listed["total_cases"] == len(listed["cases"]) == 2

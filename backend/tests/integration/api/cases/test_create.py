from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import scenarios, then
from sqlalchemy.orm import Session

from brainseg.api.cases import service
from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER, current_owner
from brainseg.database.connection import Database, database
from brainseg.database.records import CaseRecord
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case, count_cases

scenarios("create.feature")


@then("it is a draft named after its ID")
def draft_named_after_id(story: Story) -> None:
    case = story.reply.json()
    assert case["status"] == "draft"
    assert case["name"] == f"case-{case['id'][:6]}"


@then("all four scans are still missing")
def four_scans_missing(story: Story) -> None:
    case = story.reply.json()
    assert case["missing_scans"] == ["t1", "t1_contrast", "t2", "flair"]
    assert (case["scans"], case["scan_problems"]) == ([], [])


def test_twenty_requests_at_once_leave_one_blank_case(api: TestClient, db: Database) -> None:
    ready = Barrier(20)

    def press(_: int) -> tuple[int, str]:
        ready.wait()
        reply = api.post("/api/cases")
        return reply.status_code, reply.json()["id"]

    with ThreadPoolExecutor(20) as people:
        replies = list(people.map(press, range(20)))

    assert sorted(code for code, _ in replies) == [200] * 19 + [201]
    assert len({case_id for _, case_id in replies}) == 1
    assert count_cases(db) == 1


def test_an_owner_named_in_the_request_is_ignored(api: TestClient, db: Database) -> None:
    other = str(uuid4())

    reply = api.post(f"/api/cases?owner_id={other}", json={"owner_id": other})

    assert "owner_id" not in reply.json()
    with db.transaction("Not used") as session:
        saved = session.get(CaseRecord, reply.json()["id"])
        assert saved is not None
        assert saved.owner_id == LOCAL_USER


@pytest.mark.parametrize("status", ["draft", "analyzing", "done", "failed", "cancelled"])
def test_a_case_opens_at_every_status(api: TestClient, db: Database, status: str) -> None:
    made = api.post("/api/cases").json()
    change_case(db, made["id"], status=status)

    opened = api.get(f"/api/cases/{made['id']}")

    assert opened.status_code == 200
    assert opened.json() == {**made, "status": status}


def test_someone_elses_case_looks_as_if_it_does_not_exist(api: TestClient, db: Database) -> None:
    case_id = api.post("/api/cases").json()["id"]
    change_case(db, case_id, owner_id=uuid4())

    theirs, missing = api.get(f"/api/cases/{case_id}"), api.get(f"/api/cases/{uuid4()}")

    assert (theirs.status_code, theirs.json()["code"]) == (404, "case_not_found")
    assert theirs.json() == missing.json()


def test_an_id_that_is_not_one_is_refused(api: TestClient) -> None:
    reply = api.get("/api/cases/case-7f3a9c")

    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_without_postgres_create_and_open_name_what_failed(api: TestClient) -> None:
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)

    create, open_one = api.post("/api/cases"), api.get(f"/api/cases/{uuid4()}")

    assert [create.status_code, open_one.status_code] == [503, 503]
    assert create.json() == {
        "code": "storage_unavailable",
        "message": "We couldn't create your case. Please try again.",
    }
    assert open_one.json() == {
        "code": "storage_unavailable",
        "message": "We couldn't open this case. Please try again.",
    }


def test_each_owner_has_a_blank_case_of_their_own(api: TestClient, db: Database) -> None:
    mine = api.post("/api/cases")
    someone_else = uuid4()
    app.dependency_overrides[current_owner] = lambda: someone_else

    theirs = [api.post("/api/cases") for _ in range(2)]

    assert [reply.status_code for reply in (mine, *theirs)] == [201, 201, 200]
    assert theirs[0].json()["id"] == theirs[1].json()["id"] != mine.json()["id"]
    assert count_cases(db) == 2


def test_a_blank_case_that_is_used_at_that_moment_is_not_returned(
    api: TestClient, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is there when we try to add one, and no longer blank when we look for it."""
    used = api.post("/api/cases").json()["id"]
    insert = service._insert_blank_case  # noqa: SLF001 (the only step to come between)
    tries: list[bool] = []

    def use_it_meanwhile(session: Session, owner_id: UUID) -> CaseRecord | None:
        made = insert(session, owner_id)
        tries.append(made is not None)
        if made is None:
            change_case(db, used, is_blank=False)
        return made

    monkeypatch.setattr(service, "_insert_blank_case", use_it_meanwhile)
    reply = api.post("/api/cases")

    assert tries == [False, True]
    assert reply.status_code == 201
    assert reply.json()["id"] != used

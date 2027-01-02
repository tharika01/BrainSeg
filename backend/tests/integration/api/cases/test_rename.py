from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.api.cases import service
from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database, database
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case, save_cases
from tests.helpers.uploading import someone_waits, wait_until
from tests.integration.api.conftest import blank_case

scenarios("rename.feature")

NO_SUCH_CASE = "We couldn't find this case. It may have been deleted."


@given(parsers.parse("I have a case that is {status}"))
def case_at(api: TestClient, db: Database, story: Story, status: str) -> None:
    blank_case(api, story)
    change_case(db, story.case_id, status=status)


@when(parsers.parse('I rename it to "{name}"'))
def rename(api: TestClient, story: Story, name: str) -> None:
    story.replies.append(api.patch(f"/api/cases/{story.case_id}", json={"name": name}))


@when("I rename it to nothing")
def rename_to_nothing(api: TestClient, story: Story) -> None:
    rename(api, story, "")


@when("I save the name it already has")
def same_name(api: TestClient, story: Story) -> None:
    rename(api, story, f"case-{story.case_id[:6]}")


@then(parsers.parse('it is called "{name}"'))
def called(api: TestClient, story: Story, name: str) -> None:
    saved = api.get(f"/api/cases/{story.case_id}").json()
    assert story.reply.status_code == 200
    assert story.reply.json() == saved
    assert saved["name"] == name


@then(parsers.parse("it is still {status}"))
def still(story: Story, status: str) -> None:
    assert story.reply.json()["status"] == status


@then("it keeps its old name")
def old_name(api: TestClient, story: Story) -> None:
    saved = api.get(f"/api/cases/{story.case_id}").json()
    assert saved["name"] == f"case-{story.case_id[:6]}"


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        ("  Class demo  ", "Class demo"),
        ("Class\r\ndemo", "Class demo"),
        ("Class\u2028demo\n", "Class demo"),
        ("Class\x00demo", "Class demo"),
        ("x", "x"),
        ("x" * 80, "x" * 80),
        (f"  {'x' * 80}  ", "x" * 80),
        ("🧠" * 80, "🧠" * 80),
        ("<b>'; DROP TABLE cases; --", "<b>'; DROP TABLE cases; --"),
    ],
)
def test_names_are_tidied(api: TestClient, db: Database, typed: str, saved: str) -> None:
    (case_id,) = save_cases(db, 1)

    reply = api.patch(f"/api/cases/{case_id}", json={"name": typed})

    assert (reply.status_code, reply.json()["name"]) == (200, saved)
    assert api.get(f"/api/cases/{case_id}").json()["name"] == saved


@pytest.mark.parametrize(
    ("typed", "code", "message"),
    [
        ("", "name_empty", "Type a name for this case."),
        (" \n\t ", "name_empty", "Type a name for this case."),
        ("\u200b", "name_empty", "Type a name for this case."),
        ("\u200b \u200b", "name_empty", "Type a name for this case."),
        ("x" * 81, "name_too_long", "This name is too long. Use 80 characters or fewer."),
    ],
)
def test_names_that_are_refused(
    api: TestClient, db: Database, typed: str, code: str, message: str
) -> None:
    (case_id,) = save_cases(db, 1)

    reply = api.patch(f"/api/cases/{case_id}", json={"name": typed})

    assert (reply.status_code, reply.json()) == (422, {"code": code, "message": message})
    assert api.get(f"/api/cases/{case_id}").json()["name"] == f"case-{case_id[:6]}"


@pytest.mark.parametrize("body", [b"{}", b'{"name": null}', b'{"name": 5}', b"not json", b""])
def test_a_body_without_a_name_is_refused(api: TestClient, db: Database, body: bytes) -> None:
    (case_id,) = save_cases(db, 1)

    reply = api.patch(
        f"/api/cases/{case_id}", content=body, headers={"Content-Type": "application/json"}
    )

    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_an_address_that_is_not_an_id_is_refused(api: TestClient) -> None:
    reply = api.patch("/api/cases/not-an-id", json={"name": "Mine"})

    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_a_case_deleted_while_its_new_name_waits_is_not_found(
    api: TestClient, db: Database
) -> None:
    (case_id,) = save_cases(db, 1)

    with ThreadPoolExecutor() as other_tab:
        with db.transaction("Not used") as session:
            service.delete_case(session, LOCAL_USER, UUID(case_id))
            session.flush()
            renaming = other_tab.submit(api.patch, f"/api/cases/{case_id}", json={"name": "Mine"})
            wait_until(lambda: someone_waits(db))
        reply = renaming.result()

    assert (reply.status_code, reply.json()["code"]) == (404, "case_not_found")


def test_a_case_that_is_missing_or_someone_elses_is_not_found(
    api: TestClient, db: Database
) -> None:
    (theirs,) = save_cases(db, 1, owner=uuid4())

    for case_id in (theirs, str(uuid4())):
        reply = api.patch(f"/api/cases/{case_id}", json={"name": "Mine"})

        assert reply.status_code == 404
        assert reply.json() == {"code": "case_not_found", "message": NO_SUCH_CASE}


def test_without_postgres_it_says_the_name_was_not_saved(api: TestClient) -> None:
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)

    reply = api.patch(f"/api/cases/{uuid4()}", json={"name": "Class demo"})

    assert reply.status_code == 503
    assert reply.json() == {
        "code": "storage_unavailable",
        "message": "We couldn't save the new name. Please try again.",
    }

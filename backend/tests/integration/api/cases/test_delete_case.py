from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import scenarios, then, when

from brainseg.api.cases.service import find_case
from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER
from brainseg.api.scans import checks
from brainseg.api.scans.cleanup import clean_up
from brainseg.database.connection import Database, database
from brainseg.database.records import CaseStatus
from brainseg.file_store.store import FileStore
from brainseg.scan_files.intake import CleanScan, take_in
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case
from tests.helpers.uploading import (
    add,
    good_scan,
    make_older,
    saved_files,
    saved_scans,
    someone_waits,
    unfinished,
    wait_until,
)

scenarios("delete_case.feature")


@when("I try to delete the case")
def try_to_delete(api: TestClient, story: Story) -> None:
    story.replies.append(api.delete(f"/api/cases/{story.case_id or uuid4()}"))


@when("I delete the case")
def delete(api: TestClient, story: Story) -> None:
    try_to_delete(api, story)
    assert (story.reply.status_code, story.reply.content) == (204, b"")


@when("I try to delete the case while an analysis is starting")
def delete_during_start(api: TestClient, db: Database, story: Story) -> None:
    with ThreadPoolExecutor() as other_tab:
        with db.transaction("Could not start") as session:
            case = find_case(session, LOCAL_USER, UUID(story.case_id), to_change=True)
            deleting = other_tab.submit(api.delete, f"/api/cases/{story.case_id}")
            wait_until(lambda: someone_waits(db))
            case.status = CaseStatus.ANALYZING
        story.replies.append(deleting.result())
    assert (story.reply.status_code, story.reply.json()["code"]) == (409, "case_is_analyzing")


@when("I delete the case while a T2 scan is uploading")
def delete_during_upload(api: TestClient, story: Story, monkeypatch: pytest.MonkeyPatch) -> None:
    def delete_then_check(chosen: Path, clean: Path) -> CleanScan:
        delete(api, story)
        return take_in(chosen, clean)

    monkeypatch.setattr(checks, "take_in", delete_then_check)
    story.replies.append(add(api, story.case_id, "t2", good_scan(1)))


@when("I delete the case but its files can't be deleted yet")
def delete_without_files(api: TestClient, files: FileStore, story: Story) -> None:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(FileStore, "delete", lambda *_: False)
        delete(api, story)
    assert len(saved_files(files)) == 2


@then("the case is gone, with its scans and files")
def is_gone(api: TestClient, db: Database, files: FileStore, story: Story) -> None:
    assert api.get(f"/api/cases/{story.case_id}").status_code == 404
    assert api.get("/api/cases").json()["total_cases"] == 0
    assert saved_scans(db) == []
    assert saved_files(files) == unfinished(files) == []


@then("the daily cleanup deletes them")
def cleanup_deletes(db: Database, files: FileStore) -> None:
    make_older(files, hours=25)
    clean_up(db, files)
    assert saved_files(files) == []


def test_other_cases_are_untouched(api: TestClient, files: FileStore, case_id: str) -> None:
    add(api, case_id, "t1", good_scan())
    kept = api.post("/api/cases").json()["id"]
    scan = add(api, kept, "t1", good_scan(1)).json()

    assert api.delete(f"/api/cases/{case_id}").status_code == 204

    assert api.get(f"/api/cases/{kept}").json()["scans"] == [scan]
    assert {path.parent.name for path in saved_files(files)} == {scan["id"]}


def test_someone_elses_case_cannot_be_deleted(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    add(api, case_id, "t1", good_scan())
    change_case(db, case_id, owner_id=uuid4())

    reply = api.delete(f"/api/cases/{case_id}")

    assert (reply.status_code, reply.json()["code"]) == (404, "case_not_found")
    assert len(saved_files(files)) == 2


def test_an_address_that_is_not_an_id_is_refused(api: TestClient) -> None:
    reply = api.delete("/api/cases/not-an-id")
    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_without_postgres_it_says_the_case_was_not_deleted(api: TestClient) -> None:
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)

    reply = api.delete(f"/api/cases/{uuid4()}")

    assert (reply.status_code, reply.json()) == (
        503,
        {
            "code": "storage_unavailable",
            "message": "We couldn't delete this case. Please try again.",
        },
    )

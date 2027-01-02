import logging
from pathlib import Path
from threading import Event
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import scenarios, then, when

from brainseg.api.main import app
from brainseg.api.scans import checks, service
from brainseg.database.connection import Database, database
from brainseg.file_store.store import FileStore
from brainseg.scan_files.intake import CleanScan, take_in
from tests.helpers.cases import NOBODY_LISTENS_HERE, Story, change_case
from tests.helpers.made_up_scans import SPOILED
from tests.helpers.uploading import (
    add,
    good_scan,
    saved_files,
    start_upload,
    unfinished,
    wait_until,
)

scenarios("change_scan.feature")


@when("I add a different T1 scan")
def replace(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t1", good_scan(seed=1)))


@when("I replace it with a damaged file")
def replace_with_damaged(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t1", SPOILED["damaged"]["cut off at the end"]()))


@when("I remove the T1 scan")
def remove(api: TestClient, story: Story) -> None:
    try_to_remove(api, story)
    assert (story.reply.status_code, story.reply.content) == (204, b"")


@when("I try to remove the T1 scan")
def try_to_remove(api: TestClient, story: Story) -> None:
    story.replies.append(api.delete(f"/api/cases/{story.case_id or uuid4()}/scans/t1"))


@when("I stop a T1 upload halfway")
def stop_halfway(real_server: httpx2.Client, files: FileStore, story: Story) -> None:
    connection = start_upload(real_server, story.case_id, whole=False)
    wait_until(lambda: bool(unfinished(files)))
    connection.close()
    wait_until(lambda: not unfinished(files))


@when("I stop a T1 upload while it is being checked")
def stop_during_check(
    real_server: httpx2.Client, files: FileStore, story: Story, monkeypatch: pytest.MonkeyPatch
) -> None:
    checking, stopped = Event(), Event()

    def check_until_stopped(chosen: Path, clean: Path) -> CleanScan:
        checking.set()
        assert stopped.wait(timeout=10)
        return take_in(chosen, clean)

    monkeypatch.setattr(checks, "take_in", check_until_stopped)
    connection = start_upload(real_server, story.case_id, whole=True)
    assert checking.wait(timeout=10)
    connection.close()
    # One more request goes round the main loop, which has then seen the closed connection too.
    real_server.get("/api/health")
    stopped.set()
    wait_until(lambda: not unfinished(files))


@then("the T1 row shows the new scan and its picture")
def shows_new_scan(api: TestClient, story: Story) -> None:
    old, new = (reply.json() for reply in story.replies)
    assert new["id"] != old["id"]
    assert new["preview_url"] != old["preview_url"]
    assert api.get(f"/api/cases/{story.case_id}").json()["scans"] == [new]
    assert api.get(new["preview_url"]).status_code == 200


@then("only the new scan's files are kept")
def only_new_files(files: FileStore, story: Story) -> None:
    assert {path.parent.name for path in saved_files(files)} == {story.reply.json()["id"]}


def test_removing_one_scan_leaves_the_others(
    api: TestClient, files: FileStore, case_id: str
) -> None:
    kept = add(api, case_id, "t2", good_scan(1)).json()
    add(api, case_id, "t1", good_scan())

    api.delete(f"/api/cases/{case_id}/scans/t1")

    assert api.get(f"/api/cases/{case_id}").json()["scans"] == [kept]
    assert {path.parent.name for path in saved_files(files)} == {kept["id"]}


def test_someone_elses_scan_cannot_be_removed(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    add(api, case_id, "t1", good_scan())
    change_case(db, case_id, owner_id=uuid4())

    reply = api.delete(f"/api/cases/{case_id}/scans/t1")

    assert (reply.status_code, reply.json()["code"]) == (404, "case_not_found")
    assert len(saved_files(files)) == 2


def test_someone_leaving_is_not_logged_as_a_fault(
    real_server: httpx2.Client,
    files: FileStore,
    story: Story,
    case_id: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    story.case_id = case_id

    with caplog.at_level(logging.WARNING):
        stop_halfway(real_server, files, story)

    assert caplog.text == ""


@pytest.mark.parametrize("change", ["replace", "remove"])
def test_files_that_something_still_needs_are_kept(
    api: TestClient, files: FileStore, case_id: str, change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once analyses exist, one may have used the scan that leaves the slot."""
    earlier = add(api, case_id, "t1", good_scan()).json()
    monkeypatch.setattr(service, "still_needed", lambda _, scan_ids: set(scan_ids))

    if change == "replace":
        kept = [add(api, case_id, "t1", good_scan(1)).json()]
    else:
        kept = []
        api.delete(f"/api/cases/{case_id}/scans/t1")

    assert api.get(f"/api/cases/{case_id}").json()["scans"] == kept
    folders = {path.parent.name for path in saved_files(files)}
    assert folders == {earlier["id"], *(scan["id"] for scan in kept)}


def test_each_refusal_to_remove_has_its_own_code(
    api: TestClient, db: Database, case_id: str
) -> None:
    change_case(db, case_id, status="done")
    done = api.delete(f"/api/cases/{case_id}/scans/t1")
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)
    unreachable = api.delete(f"/api/cases/{case_id}/scans/t1")

    assert (done.status_code, done.json()["code"]) == (409, "not_a_draft")
    assert (unreachable.status_code, unreachable.json()["code"]) == (503, "storage_unavailable")

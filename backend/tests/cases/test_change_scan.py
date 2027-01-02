import logging
import socket
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.cases import uploads
from brainseg.database import Database
from brainseg.file_store import FileStore
from brainseg.scans.intake import CleanScan, take_in
from tests.cases.conftest import Story, blank_case, change_case
from tests.cases.uploading import add, good_scan, saved_files, saved_scans
from tests.scans.made_up import SPOILED

scenarios("change_scan.feature")


def wait_until(is_true: Callable[[], bool]) -> None:
    """Wait for the server to finish something nobody gets a reply about."""
    give_up = time.monotonic() + 10
    while not is_true():
        assert time.monotonic() < give_up, "It never happened"
        time.sleep(0.02)


def start_upload(server: httpx2.Client, case_id: str, *, whole: bool) -> socket.socket:
    """Send a T1 scan, or half of one, and leave the connection open without reading a reply."""
    scan = good_scan(seed=9)
    connection = socket.create_connection((server.base_url.host, server.base_url.port or 0))
    connection.sendall(
        f"PUT /api/cases/{case_id}/scans/t1 HTTP/1.1\r\nHost: test\r\n"
        f"Content-Length: {len(scan)}\r\n\r\n".encode()
    )
    connection.sendall(scan if whole else scan[: len(scan) // 2])
    return connection


def unfinished(files: FileStore) -> list[Path]:
    return list(files.unfinished.iterdir()) if files.unfinished.exists() else []


@given("I have a case with a T1 scan")
def case_with_scan(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    story.replies.append(add(api, story.case_id, "t1", good_scan()))


@given(parsers.parse("the case became {status} in another tab"))
def case_became(db: Database, story: Story, status: str) -> None:
    change_case(db, story.case_id, status=status)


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

    monkeypatch.setattr(uploads, "take_in", check_until_stopped)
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


@then("the earlier scan and its files are still there")
def earlier_scan_stays(db: Database, files: FileStore, story: Story) -> None:
    earlier = story.replies[0].json()["id"]
    assert [str(scan.id) for scan in saved_scans(db)] == [earlier]
    assert [path.parent.name for path in saved_files(files)] == [earlier] * 2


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

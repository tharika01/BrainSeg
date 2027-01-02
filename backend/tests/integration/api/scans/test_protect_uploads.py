import asyncio
import logging
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import parsers, scenarios, then, when

from brainseg.api import main
from brainseg.api.scans import checks, cleanup, uploads
from brainseg.api.scans.checks import PREVIEW
from brainseg.api.scans.cleanup import clean_up, clean_up_daily
from brainseg.database.connection import Database
from brainseg.file_store.places import scan_folder
from brainseg.file_store.store import FileStore
from brainseg.scan_files.intake import CleanScan, take_in
from brainseg.storage_errors import StorageUnavailableError
from tests.helpers import dying_server
from tests.helpers.cases import NOBODY_LISTENS_HERE, Story
from tests.helpers.uploading import (
    add,
    good_scan,
    make_older,
    saved_files,
    saved_scans,
    start_upload,
    unfinished,
    wait_until,
)

scenarios("protect_uploads.feature")
HOUR = 60 * 60


def reply_from(connection: socket.socket) -> httpx2.Response:
    """Read one short reply from a connection the test opened itself."""
    with connection, connection.makefile("rb") as reply:
        status = int(reply.readline().split()[1])
        lines = iter(lambda: reply.readline().strip(), b"")
        headers = dict(line.lower().split(b": ", 1) for line in lines)
        return httpx2.Response(status, content=reply.read(int(headers[b"content-length"])))


@when("a T1 upload goes silent halfway")
def goes_silent(
    real_server: httpx2.Client, files: FileStore, story: Story, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(uploads, "LONGEST_SILENCE", 0.3)
    connection = start_upload(real_server, story.case_id, whole=False)
    story.replies.append(reply_from(connection))
    assert (story.reply.status_code, story.reply.json()["code"]) == (408, "upload_interrupted")
    wait_until(lambda: not unfinished(files))


@when(parsers.parse("I add a different T1 scan and the server stops {moment}"))
def server_stops(db: Database, files: FileStore, story: Story, moment: str) -> None:
    url = db.engine.url.render_as_string(hide_password=False)
    with socket.create_server(("127.0.0.1", 0)) as door:
        command = [sys.executable, "-m", dying_server.__name__, moment, str(door.fileno()), url]
        server = subprocess.Popen([*command, str(files.root)], pass_fds=[door.fileno()])  # noqa: S603 (our own module)
        address = f"http://127.0.0.1:{door.getsockname()[1]}"
        try:
            with httpx2.Client(base_url=address, timeout=20) as client:
                upload = start_upload(client, story.case_id, whole=True, seed=1)
                assert server.wait(timeout=20) == -signal.SIGKILL
                upload.close()
        finally:
            server.kill()


@when("the daily cleanup runs while another scan is uploading")
def clean_up_during_upload(
    api: TestClient, db: Database, files: FileStore, story: Story, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_older(files, hours=25)

    def clean_up_then_check(chosen: Path, clean: Path) -> CleanScan:
        assert clean_up(db, files) == 0
        return take_in(chosen, clean)

    monkeypatch.setattr(checks, "take_in", clean_up_then_check)
    story.replies.append(add(api, story.case_id, "t2", good_scan(1)))


@when("the daily cleanup runs while Postgres is down")
def clean_up_without_postgres(files: FileStore) -> None:
    make_older(files, hours=25)
    with pytest.raises(StorageUnavailableError):
        clean_up(Database(NOBODY_LISTENS_HERE), files)


@then(parsers.re("the T1 row shows the (?P<which>earlier|new) scan and its picture"))
def row_shows(api: TestClient, story: Story, which: str) -> None:
    [scan] = api.get(f"/api/cases/{story.case_id}").json()["scans"]
    assert (scan["id"] == story.replies[0].json()["id"]) == (which == "earlier")
    assert api.get(scan["preview_url"]).status_code == 200


@then("after the daily cleanup only that scan's files are kept")
def only_used_files(db: Database, files: FileStore) -> None:
    assert clean_up(db, files) == 0, "Files this new may belong to an upload in progress"
    make_older(files, hours=25)

    assert clean_up(db, files) > 0
    [scan] = saved_scans(db)
    assert [path.parent.name for path in saved_files(files)] == [str(scan.id)] * 2
    assert unfinished(files) == []


@then("the upload still works")
def upload_works(files: FileStore, story: Story) -> None:
    assert story.reply.status_code == 200
    assert len(saved_files(files)) == 4


def save_unused_scan(files: FileStore) -> None:
    """Save files that no record points at, as a crash at the wrong moment does."""
    with files.workspace() as workspace:
        finished = workspace / "finished"
        finished.mkdir()
        (finished / PREVIEW).write_bytes(b"made up")
        files.save(scan_folder(uuid4(), uuid4()), finished)


@pytest.mark.parametrize(("hours", "removed"), [(23, 0), (25, 1)])
def test_only_files_over_a_day_old_are_removed(
    db: Database, files: FileStore, hours: int, removed: int
) -> None:
    save_unused_scan(files)
    make_older(files, hours)

    assert clean_up(db, files) == removed
    assert len(saved_files(files)) == 1 - removed


def test_a_long_upload_that_is_still_arriving_is_left_alone(db: Database, files: FileStore) -> None:
    with files.workspace() as workspace:
        (workspace / "chosen").write_bytes(b"half")
        make_older(files, hours=25)
        (workspace / "chosen").write_bytes(b"half and more")

        assert clean_up(db, files) == 0
        assert (workspace / "chosen").exists()


def test_cleaning_an_empty_store_does_nothing(db: Database, files: FileStore) -> None:
    assert clean_up(db, files) == 0


def test_a_cleanup_that_fails_is_tried_again_the_next_day(
    db: Database,
    files: FileStore,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    waits: list[float] = []

    def store() -> FileStore:
        if not waits:
            raise OSError("the disk is missing")
        return files

    async def wait(seconds: float) -> None:
        waits.append(seconds)
        if len(waits) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr(cleanup, "database", lambda: db)
    monkeypatch.setattr(cleanup, "file_store", store)
    monkeypatch.setattr("brainseg.api.scans.cleanup.asyncio.sleep", wait)

    with caplog.at_level(logging.INFO), pytest.raises(asyncio.CancelledError):
        asyncio.run(clean_up_daily())

    assert waits == [24 * HOUR] * 2
    assert "try again tomorrow: OSError" in caplog.text
    assert "removed 0 unused folders" in caplog.text


def test_files_we_did_not_make_do_not_stop_the_cleanup(db: Database, files: FileStore) -> None:
    save_unused_scan(files)
    strange = files.saved / "cases" / str(uuid4()) / "not-a-scan"
    strange.mkdir(parents=True)
    for place in (strange.parent / ".DS_Store", files.saved / "cases/.DS_Store"):
        place.write_bytes(b"made by the Mac")
    files.unfinished.mkdir(exist_ok=True)
    (files.unfinished / ".DS_Store").write_bytes(b"made by the Mac")
    make_older(files, hours=25)

    assert clean_up(db, files) == 1
    assert {path.name for path in saved_files(files)} == {".DS_Store"}


def test_the_empty_folder_of_a_deleted_case_goes_too(db: Database, files: FileStore) -> None:
    save_unused_scan(files)
    for _ in range(2):  # Losing its last scan counts as a change, so the case's folder waits a day
        make_older(files, hours=25)
        clean_up(db, files)

    assert list((files.saved / "cases").iterdir()) == []


def test_only_what_really_went_is_counted(
    db: Database, files: FileStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_unused_scan(files)
    make_older(files, hours=25)
    monkeypatch.setattr(FileStore, "delete", lambda *_: False)

    assert clean_up(db, files) == 0


def test_the_api_cleans_up_for_as_long_as_it_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    async def clean_up_until_stopped() -> None:
        seen.append("started")
        try:
            await asyncio.sleep(HOUR)
        except asyncio.CancelledError:
            seen.append("stopped")
            raise

    monkeypatch.setattr(main, "clean_up_daily", clean_up_until_stopped)
    with TestClient(main.app) as running:
        assert running.get("/api/health").status_code == 200
        assert seen == ["started"]
    assert seen == ["started", "stopped"]


def test_a_slow_upload_that_keeps_arriving_is_not_dropped(
    real_server: httpx2.Client, case_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(uploads, "LONGEST_SILENCE", 0.5)
    scan = good_scan()

    def slowly() -> Iterator[bytes]:
        for start in range(0, len(scan), len(scan) // 4 + 1):
            yield scan[start : start + len(scan) // 4 + 1]
            time.sleep(0.2)  # Longer than the limit in all, but never silent for that long

    reply = real_server.put(f"/api/cases/{case_id}/scans/t1", content=slowly())

    assert reply.status_code == 200

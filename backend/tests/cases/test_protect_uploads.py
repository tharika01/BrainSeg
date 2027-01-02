import asyncio
import logging
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import parsers, scenarios, then, when

from brainseg.cases import cleanup, uploads
from brainseg.cases.cleanup import clean_up, clean_up_daily
from brainseg.cases.scans import PREVIEW, scan_folder
from brainseg.database import Database
from brainseg.errors import StorageUnavailableError
from brainseg.file_store import FileStore
from brainseg.scans.intake import CleanScan, take_in
from tests.cases import dying_server
from tests.cases.conftest import NOBODY_LISTENS_HERE, Story
from tests.cases.uploading import (
    add,
    good_scan,
    saved_files,
    saved_scans,
    start_upload,
    unfinished,
    wait_until,
)

scenarios("protect_uploads.feature")
HOUR = 60 * 60


def make_older(files: FileStore, hours: float) -> None:
    """Pretend that everything in the store was last changed some hours ago."""
    then_ = time.time() - hours * HOUR
    for place in (files.root, *files.root.rglob("*")):
        os.utime(place, (then_, then_))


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

    monkeypatch.setattr(uploads, "take_in", clean_up_then_check)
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


@pytest.mark.parametrize(("hours", "removed"), [(23, 0), (25, 1)])
def test_only_files_over_a_day_old_are_removed(
    db: Database, files: FileStore, hours: int, removed: int
) -> None:
    with files.workspace() as workspace:
        finished = workspace / "finished"
        finished.mkdir()
        (finished / PREVIEW).write_bytes(b"made up")
        files.save(scan_folder(uuid4(), uuid4()), finished)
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
    monkeypatch.setattr("brainseg.cases.cleanup.asyncio.sleep", wait)

    with caplog.at_level(logging.INFO), pytest.raises(asyncio.CancelledError):
        asyncio.run(clean_up_daily())

    assert waits == [24 * HOUR] * 2
    assert "try again tomorrow: OSError" in caplog.text
    assert "removed 0 unused folders" in caplog.text

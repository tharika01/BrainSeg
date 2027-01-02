"""Send scans to a case, and look at what was kept."""

import os
import socket
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from brainseg.database.connection import Database
from brainseg.database.records import ScanRecord
from brainseg.file_store.store import FileStore
from tests.helpers.made_up_scans import ball, packed, scan_bytes

TYPES = ("t1", "t1_contrast", "t2", "flair")


def good_scan(seed: int = 0) -> bytes:
    return packed(scan_bytes(ball(seed)))


def add(
    api: TestClient | httpx2.Client, case_id: str, scan_type: str, content: bytes
) -> httpx2.Response:
    return api.put(f"/api/cases/{case_id}/scans/{scan_type}", content=content)


def add_together(api: TestClient, case_id: str, chosen: dict[str, bytes]) -> list[httpx2.Response]:
    with ThreadPoolExecutor(len(chosen)) as rows:
        return list(rows.map(lambda row: add(api, case_id, *row), chosen.items()))


def saved_files(files: FileStore) -> list[Path]:
    """Return every file in the store, finished or not."""
    return sorted(path for path in files.root.rglob("*") if path.is_file())


def saved_scans(db: Database) -> list[ScanRecord]:
    with db.transaction("Not used") as session:
        return list(session.scalars(select(ScanRecord)))


def wait_until(is_true: Callable[[], bool]) -> None:
    """Wait for the server to finish something nobody gets a reply about."""
    give_up = time.monotonic() + 10
    while not is_true():
        assert time.monotonic() < give_up, "It never happened"
        time.sleep(0.02)


def someone_waits(db: Database, number: int = 1) -> bool:
    """Say whether this many requests are waiting for a lock that another one holds."""
    with db.transaction("Not used") as session:
        # Only in this test's database: another checkout may be running its tests beside ours.
        waiting = session.scalar(
            text(
                "SELECT count(*) FROM pg_stat_activity"
                " WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        )
        return (waiting or 0) >= number


def start_upload(
    server: httpx2.Client, case_id: str, *, whole: bool, seed: int = 9
) -> socket.socket:
    """Send a T1 scan, or half of one, and leave the connection open without reading a reply."""
    scan = good_scan(seed)
    connection = socket.create_connection((server.base_url.host, server.base_url.port or 0))
    connection.sendall(
        f"PUT /api/cases/{case_id}/scans/t1 HTTP/1.1\r\nHost: test\r\n"
        f"Content-Length: {len(scan)}\r\n\r\n".encode()
    )
    connection.sendall(scan if whole else scan[: len(scan) // 2])
    return connection


def unfinished(files: FileStore) -> list[Path]:
    return list(files.unfinished.iterdir()) if files.unfinished.exists() else []


def make_older(files: FileStore, hours: float) -> None:
    """Pretend that everything in the store was last changed some hours ago."""
    then_ = time.time() - hours * 60 * 60
    for place in (files.root, *files.root.rglob("*")):
        os.utime(place, (then_, then_))

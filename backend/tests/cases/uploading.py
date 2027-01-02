"""Send scans to a case, and look at what was kept."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import select

from brainseg.cases.records import ScanRecord
from brainseg.database import Database
from brainseg.file_store import FileStore
from tests.scans.made_up import ball, packed, scan_bytes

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

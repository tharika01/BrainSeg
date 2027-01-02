"""Get a case ready to analyze, and look at what Start saved."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, JobRecord
from brainseg.releases.in_use import put_in_use
from tests.helpers.uploading import TYPES, add, good_scan


def use_release(db: Database, release: int) -> None:
    with db.transaction("Not used") as session:
        put_in_use(session, release)


def add_four(api: TestClient, case_id: str) -> None:
    for seed, scan_type in enumerate(TYPES):
        assert add(api, case_id, scan_type, good_scan(seed)).status_code == 200


def start(api: TestClient, case_id: str) -> tuple[int, str | None]:
    """Press Start, and return the status and any error code."""
    reply = api.post(f"/api/cases/{case_id}/analyze")
    return reply.status_code, reply.json().get("code")


def saved_analyses(db: Database) -> list[AnalysisRecord]:
    with db.transaction("Not used") as session:
        return list(session.scalars(select(AnalysisRecord)))


def saved_jobs(db: Database) -> list[JobRecord]:
    with db.transaction("Not used") as session:
        return list(session.scalars(select(JobRecord)))

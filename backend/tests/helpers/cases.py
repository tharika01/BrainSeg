"""What tests about cases share: a scenario's story, and cases saved directly."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx2
from sqlalchemy import func, select, update

from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database
from brainseg.database.records import CaseRecord

NOBODY_LISTENS_HERE = "postgresql+psycopg://brainseg:brainseg@127.0.0.1:1/brainseg"
INVALID = {
    "code": "invalid_request",
    "message": "This link doesn't look right. Go back to Cases and open it from there.",
}


@dataclass
class Story:
    """What has happened so far in one scenario."""

    case_id: str = ""
    replies: list[httpx2.Response] = field(default_factory=list)

    @property
    def reply(self) -> httpx2.Response:
        """The latest reply."""
        return self.replies[-1]


def change_case(db: Database, case_id: str, **values: object) -> None:
    """Change a saved case directly, for states the API can't reach yet."""
    with db.transaction("The test database can't be used") as session:
        session.execute(update(CaseRecord).where(CaseRecord.id == case_id).values(values))


def save_cases(db: Database, number: int, owner: UUID = LOCAL_USER) -> list[str]:
    """Save used cases, each a minute newer than the last, and return their IDs."""
    cases = [CaseRecord.blank(owner) for _ in range(number)]
    for minute, case in enumerate(cases):
        case.is_blank = False
        case.created_at = datetime(2027, 1, 1, tzinfo=UTC) + timedelta(minutes=minute)
    with db.transaction("The test database can't be used") as session:
        session.add_all(cases)
    return [str(case.id) for case in cases]


def count_cases(db: Database) -> int:
    with db.transaction("The test database can't be used") as session:
        return session.scalar(select(func.count()).select_from(CaseRecord)) or 0

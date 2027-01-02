"""The tables behind Cases."""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from brainseg.database import Record

NAME_LIMIT = 80
# Postgres finds the index below only when a query repeats this condition word for word.
ONLY_BLANK = text("is_blank")


class CaseStatus(StrEnum):
    """Where a case has got to."""

    DRAFT = "draft"
    ANALYZING = "analyzing"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(value.value) for value in values)})"


def short_name(case_id: UUID) -> str:
    """Name a case after its ID, such as case-7f3a9c."""
    return f"case-{case_id.hex[:6]}"


class CaseRecord(Record):
    """One patient's visit. It holds no patient details."""

    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(_one_of("status", CaseStatus), name="known_status"),
        # Two requests can't both leave a blank case, even at the same moment.
        Index("one_blank_case_per_owner", "owner_id", unique=True, postgresql_where=ONLY_BLANK),
        Index("newest_cases_first", "owner_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    name: Mapped[str] = mapped_column(String(NAME_LIMIT))
    status: Mapped[str] = mapped_column(Text)
    is_blank: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @classmethod
    def blank(cls, owner_id: UUID) -> "CaseRecord":
        """Describe a new draft that nobody has used yet."""
        case_id = uuid4()
        return cls(
            id=case_id,
            owner_id=owner_id,
            name=short_name(case_id),
            status=CaseStatus.DRAFT,
            is_blank=True,
            created_at=datetime.now(UTC),
        )

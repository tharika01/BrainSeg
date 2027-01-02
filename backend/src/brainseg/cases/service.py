"""The rules for cases."""

from http import HTTPStatus
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from brainseg.cases.records import ONLY_BLANK, CaseRecord
from brainseg.errors import ApiError

CREATE_TRIES = 10


class CaseNotFoundError(ApiError):
    """The case doesn't exist, or belongs to someone else. We don't say which."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND,
            "case_not_found",
            "We couldn't find this case. It may have been deleted.",
        )


def open_blank_case(session: Session, owner: UUID) -> tuple[CaseRecord, bool]:
    """Return the owner's blank case, and whether it was made just now."""
    for _ in range(CREATE_TRIES):
        if made := _insert_blank_case(session, owner):
            return made, True
        blank = select(CaseRecord).where(CaseRecord.owner_id == owner, CaseRecord.is_blank)
        if existing := session.scalar(blank):
            return existing, False
        # Someone used the blank case between the two steps, so there is room for a new one.
    raise RuntimeError("A blank case kept appearing and being used")


def _insert_blank_case(session: Session, owner: UUID) -> CaseRecord | None:
    new = CaseRecord.blank(owner)
    # Trying first, not looking first: two requests could both look and find nothing.
    return session.scalar(
        insert(CaseRecord)
        .values({column.name: getattr(new, column.name) for column in CaseRecord.__table__.columns})
        .on_conflict_do_nothing(index_elements=[CaseRecord.owner_id], index_where=ONLY_BLANK)
        .returning(CaseRecord)
    )


def find_case(session: Session, owner: UUID, case_id: UUID) -> CaseRecord:
    """Return this owner's case."""
    case = session.scalar(
        select(CaseRecord).where(CaseRecord.id == case_id, CaseRecord.owner_id == owner)
    )
    if case is None:
        raise CaseNotFoundError
    return case

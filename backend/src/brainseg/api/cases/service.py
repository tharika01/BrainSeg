"""The rules for cases."""

import re
from collections.abc import Sequence
from http import HTTPStatus
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from brainseg.api.errors import ApiError
from brainseg.database.records import NAME_LIMIT, ONLY_BLANK, CaseRecord, CaseStatus

CREATE_TRIES = 10
PAGE_SIZE = 10
# Line breaks, tabs and other control characters. Postgres can't store one of them, NUL, at all.
CONTROL_MARKS = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")


class CaseNotFoundError(ApiError):
    """The case doesn't exist, or belongs to someone else. We don't say which."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND,
            "case_not_found",
            "We couldn't find this case. It may have been deleted.",
        )


class CaseIsAnalyzingError(ApiError):
    """This would end work in progress, so cancelling has to be a choice of its own."""

    def __init__(self, what_next: str) -> None:
        super().__init__(
            HTTPStatus.CONFLICT,
            "case_is_analyzing",
            f"This case is being analyzed. Cancel the analysis first, then {what_next}.",
        )


class NameEmptyError(ApiError):
    """The new name has nothing to read in it."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.UNPROCESSABLE_ENTITY, "name_empty", "Type a name for this case."
        )


class NameTooLongError(ApiError):
    """The new name is over the limit."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "name_too_long",
            f"This name is too long. Use {NAME_LIMIT} characters or fewer.",
        )


def find_or_create_blank_case(session: Session, owner: UUID) -> tuple[CaseRecord, bool]:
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


def use_one_view(session: Session) -> None:
    """Make every question in this step see the same moment, whatever else is saved meanwhile."""
    session.connection(execution_options={"isolation_level": "REPEATABLE READ"})


def list_cases(session: Session, owner: UUID, page: int) -> tuple[Sequence[CaseRecord], int]:
    """Return one page of the owner's cases, newest first, and how many they have in all."""
    # A case deleted meanwhile can't make the two disagree.
    use_one_view(session)
    total = session.scalar(
        select(func.count()).select_from(CaseRecord).where(CaseRecord.owner_id == owner)
    )
    skipped = (page - 1) * PAGE_SIZE
    if not total or skipped >= total:
        return [], total or 0
    newest_first = (
        select(CaseRecord)
        .where(CaseRecord.owner_id == owner)
        .options(selectinload(CaseRecord.scans))
        # The ID settles ties, so no case can appear on two pages.
        .order_by(CaseRecord.created_at.desc(), CaseRecord.id.desc())
    )
    return session.scalars(newest_first.offset(skipped).limit(PAGE_SIZE)).all(), total


def find_case(
    session: Session, owner: UUID, case_id: UUID, *, to_change: bool = False
) -> CaseRecord:
    """Return this owner's case. To change it, lock it first: others then wait their turn."""
    query = select(CaseRecord).where(CaseRecord.id == case_id, CaseRecord.owner_id == owner)
    case = session.scalar(query.with_for_update() if to_change else query)
    if case is None:
        raise CaseNotFoundError
    return case


def rename_case(session: Session, owner: UUID, case_id: UUID, typed: str) -> CaseRecord:
    """Give a case the name someone typed."""
    name = _tidy_name(typed)
    case = find_case(session, owner, case_id, to_change=True)
    # Saving the name it already has isn't using the case, so a blank one stays blank.
    if name != case.name:
        case.name = name
        case.is_blank = False
    return case


def delete_case(session: Session, owner: UUID, case_id: UUID) -> None:
    """Erase a case's records. Postgres erases its scans' records with it."""
    case = find_case(session, owner, case_id, to_change=True)
    if case.status == CaseStatus.ANALYZING:
        raise CaseIsAnalyzingError("delete it")
    session.delete(case)


def _tidy_name(typed: str) -> str:
    name = CONTROL_MARKS.sub(" ", typed).strip()
    # Some marks take no space on screen, so a name made only of them would look empty.
    if not any(letter.isprintable() and not letter.isspace() for letter in name):
        raise NameEmptyError
    if len(name) > NAME_LIMIT:
        raise NameTooLongError
    return name

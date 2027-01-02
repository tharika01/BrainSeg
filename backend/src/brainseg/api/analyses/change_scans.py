"""Make a case a draft again, so a wrong scan can be replaced."""

from http import HTTPStatus
from uuid import UUID

from sqlalchemy.orm import Session

from brainseg.api.cases.service import CaseIsAnalyzingError, find_case
from brainseg.api.errors import ApiError
from brainseg.api.scans.service import still_needed
from brainseg.database.records import CaseRecord, CaseStatus
from brainseg.file_store.places import outline_folder


class CaseHasResultError(ApiError):
    """A result must always match the scans beside it."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.CONFLICT,
            "case_has_result",
            "This case already has a result. Create a new case to use different scans.",
        )


def change_scans(session: Session, owner: UUID, case_id: UUID) -> tuple[CaseRecord, list[str]]:
    """Make a case a draft again. Also return the folders that can go once this is saved."""
    # The case stays locked until this is saved. A worker, Start, Delete or an upload then waits,
    # and finds the draft.
    case = find_case(session, owner, case_id, to_change=True)
    if case.status == CaseStatus.DRAFT:
        return case, []
    if refusal := why_scans_must_stay(case):
        raise refusal
    case.status = CaseStatus.DRAFT
    return case, _forget_outlines(session, case)


def can_change_scans(case: CaseRecord) -> bool:
    """Say whether to offer Change scans on a case that was started."""
    return why_scans_must_stay(case) is None


def why_scans_must_stay(case: CaseRecord) -> ApiError | None:
    """Return the reason a started case can't be a draft again, or none if it can."""
    # The result comes first: cancelling a rerun wouldn't help, so nobody should be told to.
    if case.has_result:
        return CaseHasResultError()
    if case.status == CaseStatus.ANALYZING:
        return CaseIsAnalyzingError("change its scans")
    return None


def _forget_outlines(session: Session, case: CaseRecord) -> list[str]:
    """Forget the outlines of earlier attempts, because they belong to the old scans."""
    forgotten = [analysis.outline_id for analysis in case.analyses if analysis.outline_id]
    for analysis in case.analyses:
        analysis.outline_id = None
    session.flush()  # So the question below sees that they are forgotten
    needed = still_needed(session, forgotten)
    return [outline_folder(case.id, each) for each in forgotten if each not in needed]

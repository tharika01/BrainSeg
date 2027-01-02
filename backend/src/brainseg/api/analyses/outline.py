"""Find and read the outline of one analysis, for the 3D view."""

from http import HTTPStatus
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from brainseg.api.cases.service import find_case
from brainseg.api.dependencies import Db, Files, report_file_failure_as
from brainseg.api.errors import ApiError
from brainseg.database.records import AnalysisRecord, CaseRecord
from brainseg.file_store.places import OUTLINE, outline_folder

NO_OUTLINE = "We couldn't open this outline. Please try again."


class AnalysisNotFoundError(ApiError):
    """This case has no such analysis. It may belong to another case, which we don't say."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND,
            "analysis_not_found",
            "We couldn't find this analysis. Go back to the case and open it from there.",
        )


class OutlineNotFoundError(ApiError):
    """Find tumor hasn't finished, it found nothing, or the file is missing."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND, "outline_not_found", "There is no outline for this analysis."
        )


def read_outline(db: Db, files: Files, owner: UUID, case_id: UUID, analysis_id: UUID) -> bytes:
    """Return the outline as the compressed file we keep."""
    with db.transaction(NO_OUTLINE) as session:
        case = find_case(session, owner, case_id)
        outline_id = find_analysis(session, case, analysis_id).outline_id
    if outline_id is None:
        raise OutlineNotFoundError
    with report_file_failure_as(NO_OUTLINE):
        try:
            return files.read(f"{outline_folder(case_id, outline_id)}/{OUTLINE}")
        except FileNotFoundError as error:
            raise OutlineNotFoundError from error


def find_analysis(session: Session, case: CaseRecord, analysis_id: UUID) -> AnalysisRecord:
    """Return one analysis of this case, and never another case's."""
    analysis = session.scalar(
        select(AnalysisRecord).where(
            AnalysisRecord.id == analysis_id, AnalysisRecord.case_id == case.id
        )
    )
    if analysis is None:
        raise AnalysisNotFoundError
    return analysis

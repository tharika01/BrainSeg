"""The addresses for a case's analyses. ADR 0008 describes each one."""

from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, Response

from brainseg.api.analyses.change_scans import change_scans
from brainseg.api.analyses.contract import Analysis, describe_analysis
from brainseg.api.analyses.of_case import NO_ANALYSES, analyses_of
from brainseg.api.analyses.outline import find_analysis, read_outline
from brainseg.api.analyses.service import cancel_analysis, start_analysis
from brainseg.api.cases.contract import Case, describe_case
from brainseg.api.cases.service import find_case, use_one_view
from brainseg.api.dependencies import NII_GZ, Db, Files, send_file
from brainseg.api.errors import ErrorReply
from brainseg.api.owner import Owner
from brainseg.database.records import outline_file_name
from brainseg.workers.reports import is_service_responding

router = APIRouter(
    prefix="/api/cases/{case_id}",
    tags=["analyses"],
    responses={code: {"model": ErrorReply} for code in (404, 409, 422, 500, 503)},
)


@router.post("/analyze", status_code=HTTPStatus.ACCEPTED, responses={200: {"model": Case}})
def start(db: Db, owner: Owner, case_id: UUID, response: Response) -> Case:
    """Queue a first analysis or a rerun, or return the one that is already running."""
    with db.transaction("We couldn't start the analysis. Please try again.") as session:
        case, _, is_new = start_analysis(session, owner, case_id)
        if not is_new:
            response.status_code = HTTPStatus.OK
        # The sample is only ever offered to a draft.
        return describe_case(case, analyses_of(session, case), sample_is_here=False)


@router.post("/cancel")
def cancel(db: Db, owner: Owner, case_id: UUID) -> Case:
    """Stop the analysis at once, or return the case as it is if the analysis has ended."""
    with db.transaction("We couldn't cancel the analysis. Please try again.") as session:
        case, _ = cancel_analysis(session, owner, case_id)
        return describe_case(case, analyses_of(session, case), sample_is_here=False)


@router.get("/analyses/{analysis_id}")
def open_analysis(db: Db, owner: Owner, case_id: UUID, analysis_id: UUID) -> Analysis:
    """Return one analysis of this case, such as the one before a rerun."""
    with db.transaction("We couldn't open this analysis. Please try again.") as session:
        # It may be the one that is running, and its steps must match the rest of it.
        use_one_view(session)
        case = find_case(session, owner, case_id)
        analysis = find_analysis(session, case, analysis_id)
        return describe_analysis(
            analysis, service_responding=is_service_responding(session, analysis)
        )


@router.post("/change-scans")
def change(db: Db, files: Files, owner: Owner, case_id: UUID) -> Case:
    """Make a failed or cancelled case a draft again, with its four scans still in place."""
    with db.transaction("We couldn't make this case a draft again. Please try again.") as session:
        case, forgotten = change_scans(session, owner, case_id)
        reply = describe_case(case, NO_ANALYSES, sample_is_here=False)
    # Only now, so a record never points at an outline that is gone. One that can't be deleted is
    # left for the daily cleanup.
    for folder in forgotten:
        files.delete(folder)
    return reply


@router.get(
    "/analyses/{analysis_id}/outline",
    response_class=Response,
    responses={200: {"content": {NII_GZ: {}}}},
)
def outline(db: Db, files: Files, owner: Owner, case_id: UUID, analysis_id: UUID) -> Response:
    """Return the tumor outline of one analysis, for the 3D view."""
    content = read_outline(db, files, owner, case_id, analysis_id)
    return send_file(content, NII_GZ, outline_file_name(case_id))

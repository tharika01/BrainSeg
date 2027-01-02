"""The addresses that start and cancel an analysis. ADR 0008 describes them."""

from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, Response

from brainseg.api.analyses.service import cancel_analysis, start_analysis
from brainseg.api.cases.contract import Case, describe_case
from brainseg.api.dependencies import Db
from brainseg.api.errors import ErrorReply
from brainseg.api.owner import Owner

router = APIRouter(
    prefix="/api/cases/{case_id}",
    tags=["analyses"],
    responses={code: {"model": ErrorReply} for code in (404, 409, 422, 500, 503)},
)


@router.post("/analyze", status_code=HTTPStatus.ACCEPTED, responses={200: {"model": Case}})
def start(db: Db, owner: Owner, case_id: UUID, response: Response) -> Case:
    """Queue an analysis and answer at once, or return the one that is already running."""
    with db.transaction("We couldn't start the analysis. Please try again.") as session:
        case, analysis, is_new = start_analysis(session, owner, case_id)
        if not is_new:
            response.status_code = HTTPStatus.OK
        # The sample is only ever offered to a draft.
        return describe_case(case, analysis, sample_is_here=False)


@router.post("/cancel")
def cancel(db: Db, owner: Owner, case_id: UUID) -> Case:
    """Stop the analysis at once, or return the case as it is if the analysis has ended."""
    with db.transaction("We couldn't cancel the analysis. Please try again.") as session:
        case, analysis = cancel_analysis(session, owner, case_id)
        return describe_case(case, analysis, sample_is_here=False)

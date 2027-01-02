"""The addresses of the Cases API. ADR 0006 describes each one."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from brainseg.cases import service
from brainseg.cases.contract import Case, describe_case
from brainseg.database import Database, database
from brainseg.errors import ErrorReply
from brainseg.owner import Owner

router = APIRouter(
    prefix="/api/cases",
    tags=["cases"],
    responses={code: {"model": ErrorReply} for code in (404, 422, 500, 503)},
)
Db = Annotated[Database, Depends(database)]


# These are plain functions, so FastAPI runs each in a thread of its own. Waiting for Postgres
# then never holds up anyone else's request.
@router.post("", status_code=HTTPStatus.CREATED, responses={200: {"model": Case}})
def create_case(db: Db, owner: Owner, response: Response) -> Case:
    """Create a blank case, or return the one that exists."""
    with db.transaction("We couldn't create your case. Please try again.") as session:
        case, is_new = service.open_blank_case(session, owner)
        if not is_new:
            response.status_code = HTTPStatus.OK
        return describe_case(case)


@router.get("/{case_id}")
def open_case(db: Db, owner: Owner, case_id: UUID) -> Case:
    """Open a case, at any status."""
    with db.transaction("We couldn't open this case. Please try again.") as session:
        return describe_case(service.find_case(session, owner, case_id))

"""The addresses of the Cases API. ADR 0006 describes each one."""

import math
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from brainseg.api.analyses.newest import newest_analyses
from brainseg.api.analyses.of_case import NO_ANALYSES, analyses_of
from brainseg.api.cases import service
from brainseg.api.cases.contract import (
    Case,
    NewName,
    PageOfCases,
    describe_case,
    describe_row,
)
from brainseg.api.dependencies import Db, Files
from brainseg.api.errors import ErrorReply
from brainseg.api.owner import Owner
from brainseg.api.scans.sample import Sample
from brainseg.file_store.places import case_folder

router = APIRouter(
    prefix="/api/cases",
    tags=["cases"],
    responses={code: {"model": ErrorReply} for code in (404, 422, 500, 503)},
)


# These are plain functions, so FastAPI runs each in a thread of its own. Waiting for Postgres
# then never holds up anyone else's request.
@router.post("", status_code=HTTPStatus.CREATED, responses={200: {"model": Case}})
def create_case(db: Db, owner: Owner, sample: Sample, response: Response) -> Case:
    """Create a blank case, or return the one that exists."""
    with db.transaction("We couldn't create your case. Please try again.") as session:
        case, is_new = service.find_or_create_blank_case(session, owner)
        if not is_new:
            response.status_code = HTTPStatus.OK
        return describe_case(case, NO_ANALYSES, sample_is_here=sample.is_here())


@router.get("")
def list_cases(db: Db, owner: Owner, page: Annotated[int, Query(ge=1)] = 1) -> PageOfCases:
    """List one page of the owner's cases. A page past the end has no cases and the real totals."""
    with db.transaction("We couldn't load your cases. Please try again.") as session:
        cases, total = service.list_cases(session, owner, page)
        analyses = newest_analyses(session, cases)
        return PageOfCases(
            cases=[describe_row(case, analyses.get(case.id)) for case in cases],
            page=page,
            page_size=service.PAGE_SIZE,
            total_cases=total,
            total_pages=math.ceil(total / service.PAGE_SIZE),
        )


@router.get("/{case_id}")
def open_case(db: Db, owner: Owner, sample: Sample, case_id: UUID) -> Case:
    """Open a case, at any status."""
    with db.transaction("We couldn't open this case. Please try again.") as session:
        # A worker may save a step right now, and the status must match the steps beside it.
        service.use_one_view(session)
        case = service.find_case(session, owner, case_id)
        return describe_case(case, analyses_of(session, case), sample_is_here=sample.is_here())


@router.patch("/{case_id}")
def rename_case(db: Db, owner: Owner, sample: Sample, case_id: UUID, new: NewName) -> Case:
    """Rename a case, at any status."""
    with db.transaction("We couldn't save the new name. Please try again.") as session:
        case = service.rename_case(session, owner, case_id, new.name)
        return describe_case(case, analyses_of(session, case), sample_is_here=sample.is_here())


@router.delete(
    "/{case_id}",
    status_code=HTTPStatus.NO_CONTENT,
    responses={HTTPStatus.CONFLICT: {"model": ErrorReply}},
)
def delete_case(db: Db, files: Files, owner: Owner, case_id: UUID) -> None:
    """Erase a case, its scans and its results, unless it is being analyzed."""
    with db.transaction("We couldn't delete this case. Please try again.") as session:
        service.delete_case(session, owner, case_id)
    # Only now, so a case that is still in the list never has missing files.
    files.delete(case_folder(case_id))

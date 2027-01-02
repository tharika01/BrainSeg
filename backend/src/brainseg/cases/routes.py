"""The addresses of the Cases API. ADR 0006 describes each one."""

import math
from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from brainseg.cases import service
from brainseg.cases.contract import Case, CaseList, NewName, describe_case, describe_row
from brainseg.cases.places import case_folder
from brainseg.cases.sample import Sample
from brainseg.database import Database, database
from brainseg.errors import ErrorReply, StorageUnavailableError
from brainseg.file_store import FileStore, file_store
from brainseg.owner import Owner

router = APIRouter(
    prefix="/api/cases",
    tags=["cases"],
    responses={code: {"model": ErrorReply} for code in (404, 422, 500, 503)},
)
Db = Annotated[Database, Depends(database)]
Files = Annotated[FileStore, Depends(file_store)]


@contextmanager
def files_or(failure: str) -> Iterator[None]:
    """Say `failure` if the disk is full, missing or can't be read."""
    try:
        yield
    except OSError as error:
        raise StorageUnavailableError(failure) from error


# These are plain functions, so FastAPI runs each in a thread of its own. Waiting for Postgres
# then never holds up anyone else's request.
@router.post("", status_code=HTTPStatus.CREATED, responses={200: {"model": Case}})
def create_case(db: Db, owner: Owner, sample: Sample, response: Response) -> Case:
    """Create a blank case, or return the one that exists."""
    with db.transaction("We couldn't create your case. Please try again.") as session:
        case, is_new = service.open_blank_case(session, owner)
        if not is_new:
            response.status_code = HTTPStatus.OK
        return describe_case(case, sample_is_here=sample.is_here())


@router.get("")
def list_cases(db: Db, owner: Owner, page: Annotated[int, Query(ge=1)] = 1) -> CaseList:
    """List one page of the owner's cases. A page past the end has no cases and the real totals."""
    with db.transaction("We couldn't load your cases. Please try again.") as session:
        cases, total = service.list_cases(session, owner, page)
        return CaseList(
            cases=[describe_row(case) for case in cases],
            page=page,
            page_size=service.PAGE_SIZE,
            total_cases=total,
            total_pages=math.ceil(total / service.PAGE_SIZE),
        )


@router.get("/{case_id}")
def open_case(db: Db, owner: Owner, sample: Sample, case_id: UUID) -> Case:
    """Open a case, at any status."""
    with db.transaction("We couldn't open this case. Please try again.") as session:
        case = service.find_case(session, owner, case_id)
        return describe_case(case, sample_is_here=sample.is_here())


@router.patch("/{case_id}")
def rename_case(db: Db, owner: Owner, sample: Sample, case_id: UUID, new: NewName) -> Case:
    """Rename a case, at any status."""
    with db.transaction("We couldn't save the new name. Please try again.") as session:
        case = service.rename_case(session, owner, case_id, new.name)
        return describe_case(case, sample_is_here=sample.is_here())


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

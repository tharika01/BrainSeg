"""The address that fills a blank case with the sample patient. ADR 0007 describes it."""

from uuid import UUID

from fastapi import APIRouter

from brainseg.api.analyses.of_case import NO_ANALYSES
from brainseg.api.cases.contract import Case, describe_case
from brainseg.api.dependencies import Db, Files, report_file_failure_as
from brainseg.api.errors import ErrorReply
from brainseg.api.owner import Owner
from brainseg.api.scans.sample import NOT_ADDED, Sample, add_to_blank_case

router = APIRouter(
    prefix="/api/cases/{case_id}/sample-scans",
    tags=["scans"],
    responses={code: {"model": ErrorReply} for code in (404, 409, 422, 500, 503)},
)


@router.post("")
def add_sample(db: Db, files: Files, owner: Owner, sample: Sample, case_id: UUID) -> Case:
    """Fill a blank case with the sample patient's four scans, or change nothing."""
    with report_file_failure_as(NOT_ADDED):
        case = add_to_blank_case(db, files, owner, sample, case_id)
    return describe_case(case, NO_ANALYSES, sample_is_here=True)

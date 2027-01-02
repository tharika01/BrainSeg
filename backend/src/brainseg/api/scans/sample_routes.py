"""The address that fills a blank case with the sample patient. ADR 0007 describes it."""

from uuid import UUID

from fastapi import APIRouter

from brainseg.api.cases.contract import Case, describe_case
from brainseg.api.cases.service import CaseNotFoundError
from brainseg.api.dependencies import Db, Files, files_or
from brainseg.api.owner import Owner
from brainseg.api.scans import sample as samples
from brainseg.errors import ErrorReply
from brainseg.file_store.places import scan_folder

router = APIRouter(
    prefix="/api/cases/{case_id}/sample-scans",
    tags=["scans"],
    responses={code: {"model": ErrorReply} for code in (404, 409, 422, 500, 503)},
)
NOT_ADDED = "We couldn't add the sample patient. Please try again."


@router.post("")
def add_sample(db: Db, files: Files, owner: Owner, sample: samples.Sample, case_id: UUID) -> Case:
    """Fill a blank case with the sample patient's four scans, or change nothing."""
    # Refuse early, before a second of work. What counts is asking again once the scans are ready.
    with db.transaction(NOT_ADDED) as session:
        samples.find_blank_case(session, owner, case_id)
    with files_or(NOT_ADDED), files.workspace() as workspace:
        ready = samples.prepare(sample, case_id, workspace)
        _save_all(files, case_id, ready)
    try:
        # One step, so nobody can ever open a case with only some of the sample in it.
        with db.transaction(NOT_ADDED) as session:
            case = samples.find_blank_case(session, owner, case_id)
            samples.fill_case(case, ready)
            return describe_case(case, sample_is_here=True)
    except (CaseNotFoundError, samples.CaseNotBlankError):
        _delete_all(files, case_id, ready)
        raise
    # When Postgres stops answering we can't know whether it saved the records. The files stay, as
    # with an upload, and the daily cleanup removes them if it didn't.


def _save_all(files: Files, case_id: UUID, ready: list[samples.PreparedScan]) -> None:
    try:
        for scan in ready:
            files.save(scan_folder(case_id, scan.id), scan.folder)
    except OSError:
        _delete_all(files, case_id, ready)
        raise


def _delete_all(files: Files, case_id: UUID, ready: list[samples.PreparedScan]) -> None:
    for scan in ready:
        files.delete(scan_folder(case_id, scan.id))

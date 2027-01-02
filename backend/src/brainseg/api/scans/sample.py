"""The one real patient anyone can try BrainSeg with."""

import logging
from collections.abc import Sequence
from concurrent.futures import wait
from http import HTTPStatus
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session

from brainseg.api.cases.service import CaseNotFoundError, find_case
from brainseg.api.errors import ApiError
from brainseg.api.scans.checks import CHECKS, CheckedScan, check_and_clean
from brainseg.api.scans.service import fill_slot
from brainseg.database.connection import Database
from brainseg.database.records import CaseRecord, CaseStatus, ScanType
from brainseg.file_store.places import scan_folder
from brainseg.file_store.store import FileStore
from brainseg.paths import DATA
from brainseg.scan_files.refusals import RefusedScanError

log = logging.getLogger(__name__)

NOT_ADDED = "We couldn't add the sample patient. Please try again."
# A public patient (UCSF-PDGM, CC BY 4.0), and the same one as on the Overview page. Our models
# learned from this patient, which is why the page shows a notice beside the scans.
PATIENT = "UCSF-PDGM-0103"
FILE_ENDINGS = {
    ScanType.T1: "T1",
    ScanType.T1_CONTRAST: "T1c",
    ScanType.T2: "T2",
    ScanType.FLAIR: "FLAIR",
}


class CaseNotBlankError(ApiError):
    """The sample never mixes with, or replaces, what someone already put in a case."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.CONFLICT,
            "case_not_blank",
            "This case has already been used. Create a new case to try the sample patient.",
        )


class SampleUnavailableError(ApiError):
    """The sample's scans aren't on this computer, or can't be used."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.SERVICE_UNAVAILABLE,
            "sample_unavailable",
            "The sample patient isn't available on this computer.",
        )


class SamplePatient:
    """The sample's four scans, if this computer has them. They are never in Git."""

    def __init__(self, folder: Path) -> None:
        self.files = {
            kind: folder / f"{PATIENT}_{ending}.nii.gz" for kind, ending in FILE_ENDINGS.items()
        }

    def is_here(self) -> bool:
        """Say whether all four scans are on this computer."""
        return all(file.is_file() for file in self.files.values())


def sample_patient() -> SamplePatient:
    """Return the sample from the folder its dataset was downloaded to."""
    return SamplePatient(DATA / "raw" / "ucsf-pdgm" / PATIENT)


Sample = Annotated[SamplePatient, Depends(sample_patient)]


def add_to_blank_case(
    db: Database, files: FileStore, owner: UUID, sample: SamplePatient, case_id: UUID
) -> CaseRecord:
    """Fill a blank case with all four scans, or change nothing."""
    # Refuse early, before a second of work. What counts is asking again once the scans are ready.
    with db.transaction(NOT_ADDED) as session:
        _find_blank_case(session, owner, case_id)
    with files.workspace() as workspace:
        scans = check_all(sample, case_id, workspace)
        _save_files(files, case_id, scans)
    try:
        # One step, so nobody can ever open a case with only some of the sample in it.
        with db.transaction(NOT_ADDED) as session:
            case = _find_blank_case(session, owner, case_id)
            for scan in scans:
                fill_slot(case, scan, is_sample=True)
    except (CaseNotFoundError, CaseNotBlankError):
        _delete_files(files, case_id, scans)
        raise
    # When Postgres stops answering we can't know whether it saved the records. The files stay, as
    # with an upload, and the daily cleanup removes them if it didn't.
    return case


def check_all(sample: SamplePatient, case_id: UUID, workspace: Path) -> list[CheckedScan]:
    """Put the sample's scans through the same checks and cleaning as anyone's upload."""

    def check_one(scan_type: ScanType, file: Path) -> CheckedScan:
        try:
            return check_and_clean(file, case_id, scan_type, workspace / scan_type)
        except RefusedScanError as refused:
            log.warning("The sample's %s scan was refused: %s", scan_type, refused.reason)
            raise SampleUnavailableError from refused

    if not sample.is_here():
        raise SampleUnavailableError
    checks = [CHECKS.submit(check_one, *each) for each in sample.files.items()]
    # Wait for all four, even if one fails, so none is still writing when the workspace goes.
    wait(checks)
    return [check.result() for check in checks]


def _find_blank_case(session: Session, owner: UUID, case_id: UUID) -> CaseRecord:
    """Return a case nobody has used. It stays locked, so it can't be used until this is saved."""
    case = find_case(session, owner, case_id, to_change=True)
    if not case.is_blank or case.status != CaseStatus.DRAFT:
        raise CaseNotBlankError
    return case


def _save_files(files: FileStore, case_id: UUID, scans: Sequence[CheckedScan]) -> None:
    try:
        for scan in scans:
            files.save(scan_folder(case_id, scan.id), scan.folder)
    except OSError:
        _delete_files(files, case_id, scans)
        raise


def _delete_files(files: FileStore, case_id: UUID, scans: Sequence[CheckedScan]) -> None:
    for scan in scans:
        files.delete(scan_folder(case_id, scan.id))

"""The one real patient anyone can try BrainSeg with."""

from collections.abc import Sequence
from concurrent.futures import wait
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends
from sqlalchemy.orm import Session

from brainseg.api.cases.service import find_case
from brainseg.api.scans.service import PREVIEW
from brainseg.api.scans.uploads import CHECKS
from brainseg.database.records import CaseRecord, CaseStatus, ScanRecord, ScanType, scan_file_name
from brainseg.errors import ApiError
from brainseg.paths import DATA
from brainseg.scan_files.intake import CleanScan, take_in
from brainseg.scan_files.refusals import RefusedScanError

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


class PreparedScan:
    """A sample scan that passed the checks, in a folder that is ready to save."""

    def __init__(self, scan_type: ScanType, folder: Path, clean: CleanScan) -> None:
        self.id = uuid4()
        self.scan_type = scan_type
        self.folder = folder
        self.clean = clean


def prepare(sample: SamplePatient, case_id: UUID, workspace: Path) -> list[PreparedScan]:
    """Put the sample's scans through the same checks and cleaning as anyone's upload."""

    def prepare_one(kind: ScanType, file: Path) -> PreparedScan:
        folder = workspace / kind
        folder.mkdir()
        clean = take_in(file, folder / scan_file_name(case_id, kind))
        (folder / PREVIEW).write_bytes(clean.preview)
        return PreparedScan(kind, folder, clean)

    if not sample.is_here():
        raise SampleUnavailableError
    checks = [CHECKS.submit(prepare_one, *each) for each in sample.files.items()]
    # Wait for all four, even if one fails, so none is still writing when the workspace goes.
    wait(checks)
    try:
        return [check.result() for check in checks]
    except RefusedScanError as refused:
        raise SampleUnavailableError from refused


def find_blank_case(session: Session, owner: UUID, case_id: UUID) -> CaseRecord:
    """Return a case nobody has used. It stays locked, so it can't be used until this is saved."""
    case = find_case(session, owner, case_id, to_change=True)
    if not case.is_blank or case.status != CaseStatus.DRAFT:
        raise CaseNotBlankError
    return case


def fill_case(case: CaseRecord, scans: Sequence[PreparedScan]) -> None:
    """Put the sample's scans in a blank case, marked as the sample's."""
    added_at = datetime.now(UTC)
    case.scans = [
        ScanRecord(
            id=scan.id,
            case_id=case.id,
            scan_type=scan.scan_type,
            fingerprint=scan.clean.fingerprint,
            position=scan.clean.position,
            is_sample=True,
            added_at=added_at,
        )
        for scan in scans
    ]
    case.is_blank = False

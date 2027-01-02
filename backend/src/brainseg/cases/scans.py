"""The rules for the scans inside a case."""

from datetime import UTC, datetime
from http import HTTPStatus
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from brainseg.cases.records import CaseRecord, CaseStatus, ScanRecord, ScanType
from brainseg.cases.service import find_case
from brainseg.errors import ApiError
from brainseg.scans.intake import CleanScan

PREVIEW = "preview.png"

WHY_NOT = {
    CaseStatus.ANALYZING: "This case is already being analyzed, so its scans can't change.",
    CaseStatus.DONE: (
        "This case has already been analyzed. Create a new case to use different scans."
    ),
    CaseStatus.FAILED: "To use different scans in this case, choose Change scans first.",
    CaseStatus.CANCELLED: "To use different scans in this case, choose Change scans first.",
}


class NotADraftError(ApiError):
    """Scans can change only in a draft."""

    def __init__(self, status: CaseStatus) -> None:
        super().__init__(HTTPStatus.CONFLICT, "not_a_draft", WHY_NOT[status])


def scan_folder(case_id: UUID, scan_id: UUID) -> str:
    """Name the folder that holds a scan's files. Full IDs, so two cases can never mix."""
    return f"cases/{case_id}/{scan_id}"


def find_draft(session: Session, owner: UUID, case_id: UUID) -> CaseRecord:
    """Return a case whose scans may change. It stays locked, so it can't stop being a draft."""
    case = find_case(session, owner, case_id, to_change=True)
    if case.status != CaseStatus.DRAFT:
        raise NotADraftError(CaseStatus(case.status))
    return case


def fill_slot(
    case: CaseRecord, scan_type: ScanType, scan_id: UUID, clean: CleanScan, session: Session
) -> tuple[ScanRecord, UUID | None]:
    """Point a slot at a new scan. Return its record, and the ID of the scan it replaced."""
    replaced = session.scalar(
        delete(ScanRecord)
        .where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
        .returning(ScanRecord.id)
    )
    scan = ScanRecord(
        id=scan_id,
        case_id=case.id,
        scan_type=scan_type,
        fingerprint=clean.fingerprint,
        position=clean.position,
        is_sample=False,
        added_at=datetime.now(UTC),
    )
    session.add(scan)
    case.is_blank = False
    return scan, replaced


def find_scan(session: Session, case: CaseRecord, scan_type: ScanType) -> ScanRecord | None:
    """Return the scan in a slot, if there is one."""
    return session.scalar(
        select(ScanRecord).where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
    )

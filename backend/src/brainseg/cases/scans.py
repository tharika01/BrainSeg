"""The rules for the scans inside a case."""

from collections.abc import Collection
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


def still_needed(session: Session, scan_ids: Collection[UUID]) -> set[UUID]:
    """Return the scans whose files must stay. Every deletion of files asks here first."""
    # Once analyses exist, the scans they used belong here too, even after a slot moved on.
    return set(session.scalars(select(ScanRecord.id).where(ScanRecord.id.in_(scan_ids))))


def empty_slot(session: Session, case: CaseRecord, scan_type: ScanType) -> list[str]:
    """Forget the scan in a slot, if any. Return the folders that can go once this is saved."""
    removed = session.scalars(
        delete(ScanRecord)
        .where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
        .returning(ScanRecord.id)
    ).all()
    needed = still_needed(session, removed)
    return [scan_folder(case.id, scan_id) for scan_id in removed if scan_id not in needed]


def fill_slot(
    session: Session, case: CaseRecord, scan_type: ScanType, scan_id: UUID, clean: CleanScan
) -> ScanRecord:
    """Put a new scan in an empty slot."""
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
    return scan


def find_scan(session: Session, case: CaseRecord, scan_type: ScanType) -> ScanRecord | None:
    """Return the scan in a slot, if there is one."""
    return session.scalar(
        select(ScanRecord).where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
    )

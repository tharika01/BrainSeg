"""The rules for the scans inside a case."""

from collections.abc import Collection
from datetime import UTC, datetime
from http import HTTPStatus
from uuid import UUID

from sqlalchemy import delete, select, union_all
from sqlalchemy.orm import Session

from brainseg.api.cases.service import find_case
from brainseg.api.errors import ApiError
from brainseg.api.scans.checks import CheckedScan
from brainseg.database.records import (
    AnalysisRecord,
    CaseRecord,
    CaseStatus,
    ScanRecord,
    ScanType,
)
from brainseg.file_store.places import scan_folder

ALREADY_ANALYZED = "This case has already been analyzed. Create a new case to use different scans."
WHY_SCANS_CANT_CHANGE = {
    CaseStatus.ANALYZING: "This case is already being analyzed, so its scans can't change.",
    CaseStatus.DONE: ALREADY_ANALYZED,
    CaseStatus.FAILED: "To use different scans in this case, choose Change scans first.",
    CaseStatus.CANCELLED: "To use different scans in this case, choose Change scans first.",
}


class NotADraftError(ApiError):
    """Scans can change only in a draft."""

    def __init__(self, case: CaseRecord) -> None:
        # With an earlier result, a failed or cancelled case can't be changed at all.
        has_stopped = case.status in {CaseStatus.FAILED, CaseStatus.CANCELLED}
        why = (
            ALREADY_ANALYZED
            if has_stopped and case.has_result
            else WHY_SCANS_CANT_CHANGE[CaseStatus(case.status)]
        )
        super().__init__(HTTPStatus.CONFLICT, "not_a_draft", why)


def find_draft(session: Session, owner: UUID, case_id: UUID) -> CaseRecord:
    """Return a case whose scans may change. It stays locked, so it can't stop being a draft."""
    case = find_case(session, owner, case_id, to_change=True)
    if case.status != CaseStatus.DRAFT:
        raise NotADraftError(case)
    return case


def still_needed(session: Session, file_ids: Collection[UUID]) -> set[UUID]:
    """Return the scans and outlines whose files must stay. Every deletion of files asks first."""
    # A scan is needed for as long as it is in a slot. That covers analyses too: while one runs, and
    # for good once one has a result, the case can't be a draft, so its scans can't leave their
    # slots. An attempt that failed or was cancelled doesn't need its scans or outline any more.
    scans = select(ScanRecord.id).where(ScanRecord.id.in_(file_ids))
    outlines = select(AnalysisRecord.outline_id).where(AnalysisRecord.outline_id.in_(file_ids))
    return {needed for needed in session.scalars(union_all(scans, outlines)) if needed}


def empty_slot(session: Session, case: CaseRecord, scan_type: ScanType) -> list[str]:
    """Forget the scan in a slot, if any. Return the folders that can go once this is saved."""
    removed = session.scalars(
        delete(ScanRecord)
        .where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
        .returning(ScanRecord.id)
    ).all()
    needed = still_needed(session, removed)
    return [scan_folder(case.id, scan_id) for scan_id in removed if scan_id not in needed]


def fill_slot(case: CaseRecord, scan: CheckedScan, *, is_sample: bool) -> ScanRecord:
    """Put a new scan in an empty slot."""
    record = ScanRecord(
        id=scan.id,
        case_id=case.id,
        scan_type=scan.scan_type,
        fingerprint=scan.clean.fingerprint,
        position=scan.clean.position,
        is_sample=is_sample,
        added_at=datetime.now(UTC),
    )
    case.scans.append(record)
    case.is_blank = False
    return record


def find_scan(session: Session, case: CaseRecord, scan_type: ScanType) -> ScanRecord | None:
    """Return the scan in a slot, if there is one."""
    return session.scalar(
        select(ScanRecord).where(ScanRecord.case_id == case.id, ScanRecord.scan_type == scan_type)
    )

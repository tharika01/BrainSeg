"""What the Cases API sends. The website's types are generated from these classes."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from brainseg.api.analyses.contract import (
    Analysis,
    PreviousAnalysis,
    describe_analysis,
    describe_previous,
    step_to_name,
)
from brainseg.api.analyses.of_case import CaseAnalyses
from brainseg.api.scans.contract import Scan, describe_scan, preview_url_of
from brainseg.api.scans.problems import ScanProblem, find_problems
from brainseg.database.records import (
    AnalysisRecord,
    CaseRecord,
    CaseStatus,
    Result,
    ScanRecord,
    ScanType,
    Step,
)
from brainseg.releases.in_use import MadeUp, made_up_in


class Case(BaseModel):
    """A case, with the same fields at every status."""

    id: UUID
    name: str
    status: CaseStatus
    created_at: datetime
    scans: list[Scan]
    missing_scans: list[ScanType]
    scan_problems: list[ScanProblem]
    can_add_sample: bool
    # The newest one, or null for a draft.
    analysis: Analysis | None
    # The earlier ones that have a result, newest first.
    previous_analyses: list[PreviousAnalysis]
    can_rerun: bool
    can_change_scans: bool


class NewName(BaseModel):
    """What the website sends to rename a case."""

    name: str


class CaseRow(BaseModel):
    """Only what one row of the list needs."""

    id: UUID
    name: str
    status: CaseStatus
    created_at: datetime
    scan_count: int
    preview_url: str | None
    current_step: Step | None
    result: Result | None
    # The list names the result too, so it must say when no real model gave it.
    made_up: MadeUp | None


class PageOfCases(BaseModel):
    """One page of an owner's cases, newest first."""

    cases: list[CaseRow]
    page: int
    page_size: int
    total_cases: int
    total_pages: int


def describe_row(record: CaseRecord, analysis: AnalysisRecord | None) -> CaseRow:
    """Turn a saved case into one row of the list."""
    scans = _in_order(record)
    return CaseRow(
        id=record.id,
        name=record.name,
        status=CaseStatus(record.status),
        created_at=record.created_at,
        scan_count=len(scans),
        preview_url=preview_url_of(scans[0]) if scans else None,
        current_step=step_to_name(analysis) if analysis else None,
        result=Result(analysis.result) if analysis and analysis.result else None,
        made_up=made_up_in(analysis.release) if analysis else None,
    )


def describe_case(record: CaseRecord, analyses: CaseAnalyses, *, sample_is_here: bool) -> Case:
    """Turn a saved case into what the website receives."""
    newest = analyses.newest
    scans = _in_order(record)
    filled = {scan.scan_type for scan in scans}
    return Case(
        id=record.id,
        name=record.name,
        status=CaseStatus(record.status),
        created_at=record.created_at,
        scans=[describe_scan(scan) for scan in scans],
        missing_scans=[kind for kind in ScanType if kind not in filled],
        scan_problems=find_problems(scans),
        can_add_sample=sample_is_here and record.is_blank and record.status == CaseStatus.DRAFT,
        analysis=(
            describe_analysis(newest, service_responding=analyses.service_responding)
            if newest
            else None
        ),
        previous_analyses=[describe_previous(earlier) for earlier in analyses.earlier],
        can_rerun=analyses.can_rerun,
        can_change_scans=analyses.can_change_scans,
    )


def _in_order(record: CaseRecord) -> list[ScanRecord]:
    order = list(ScanType)
    return sorted(record.scans, key=lambda scan: order.index(ScanType(scan.scan_type)))

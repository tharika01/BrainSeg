"""The rules for starting, rerunning and cancelling an analysis."""

from datetime import UTC, datetime
from http import HTTPStatus
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from brainseg.api.analyses.newest import newest_analysis
from brainseg.api.cases.service import find_case
from brainseg.api.errors import ApiError
from brainseg.api.scans.problems import find_problems
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisScanRecord,
    AnalysisStatus,
    CaseRecord,
    CaseStatus,
    Queue,
    ScanType,
    Step,
    StepRecord,
    StepStatus,
)
from brainseg.releases.in_use import find_in_use
from brainseg.workers.queue import add_job
from brainseg.workers.running import cancel_running


class AnalysisNotAvailableError(ApiError):
    """No release is in use, so there is nothing to analyze with."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.SERVICE_UNAVAILABLE,
            "analysis_not_available",
            "Analysis isn't available yet, because no models are in use. Your scans are saved.",
        )


class ScansMissingError(ApiError):
    """The models need all four scans."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.CONFLICT, "scans_missing", "Add all four scans before you start."
        )


class ScansDoNotMatchError(ApiError):
    """The four scans can't be read together. The page says why beside them."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.CONFLICT,
            "scans_do_not_match",
            "These scans don't belong together. Check the notes beside them, then start again.",
        )


class AlreadyAnalyzedError(ApiError):
    """The same models on the same scans would only give the same result."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.CONFLICT,
            "already_analyzed",
            "This case already has a result from the models in use.",
        )


class NotAnalyzingError(ApiError):
    """A draft has never been started, so there is nothing to stop."""

    def __init__(self) -> None:
        super().__init__(HTTPStatus.CONFLICT, "not_analyzing", "There is no analysis to cancel.")


def start_analysis(
    session: Session, owner: UUID, case_id: UUID
) -> tuple[CaseRecord, AnalysisRecord, bool]:
    """Return the case, the analysis it is running, and whether that was started just now."""
    # The case stays locked until all of this is saved, so a second Start waits for the first.
    case = find_case(session, owner, case_id, to_change=True)
    newest = newest_analysis(session, case)
    if newest and case.status == CaseStatus.ANALYZING:
        return case, newest, False
    return case, _save_start(session, case, _release_for(session, case, newest)), True


def can_rerun(session: Session, case: CaseRecord, newest: AnalysisRecord) -> bool:
    """Say whether pressing Rerun now would start another analysis."""
    if case.status == CaseStatus.ANALYZING:
        return False
    try:
        _release_for(session, case, newest)
    except ApiError:
        return False
    return True


def _release_for(session: Session, case: CaseRecord, newest: AnalysisRecord | None) -> int:
    """Return the release a new analysis would use, or raise the reason it can't start."""
    release = find_in_use(session)
    if release is None:
        raise AnalysisNotAvailableError
    if newest and case.status == CaseStatus.DONE and newest.release == release:
        raise AlreadyAnalyzedError
    _check_scans(case)
    return release


def cancel_analysis(
    session: Session, owner: UUID, case_id: UUID
) -> tuple[CaseRecord, AnalysisRecord]:
    """Make sure a case's analysis isn't running. One that ended first stays as it ended."""
    # A worker that is saving right now holds this lock, so its result counts before we look.
    case = find_case(session, owner, case_id, to_change=True)
    newest = newest_analysis(session, case)
    if newest is None:
        raise NotAnalyzingError
    cancel_running(session, case.id, newest.id)
    return case, newest


def _check_scans(case: CaseRecord) -> None:
    """Look again, because another tab may have changed the scans since the page showed them."""
    if {scan.scan_type for scan in case.scans} != set(ScanType):
        raise ScansMissingError
    if find_problems(case.scans):
        raise ScansDoNotMatchError


def _save_start(session: Session, case: CaseRecord, release: int) -> AnalysisRecord:
    now = datetime.now(UTC)
    analysis = AnalysisRecord(
        id=uuid4(),
        case_id=case.id,
        release=release,
        status=AnalysisStatus.ANALYZING,
        started_at=now,
        steps=[StepRecord(step=step, status=StepStatus.WAITING) for step in Step],
        scans=[
            AnalysisScanRecord(
                scan_type=scan.scan_type, scan_id=scan.id, fingerprint=scan.fingerprint
            )
            for scan in case.scans
        ],
    )
    session.add(analysis)
    session.flush()  # The job below points at the analysis, so Postgres needs that one first
    add_job(session, analysis.id, Queue.OUTLINE)
    case.status = CaseStatus.ANALYZING
    return analysis

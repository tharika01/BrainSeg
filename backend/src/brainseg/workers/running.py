"""Change an analysis that is running. Everything that changes with it changes here."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from brainseg.database.connection import Record
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisStatus,
    CaseRecord,
    CaseStatus,
    JobRecord,
    Result,
    Step,
    StepStatus,
)

# What becomes of the steps that haven't finished when an analysis ends. Skipped means never run.
UNFINISHED_STEPS = {
    AnalysisStatus.DONE: {
        StepStatus.RUNNING: StepStatus.DONE,
        StepStatus.WAITING: StepStatus.SKIPPED,
    },
    AnalysisStatus.FAILED: {
        StepStatus.RUNNING: StepStatus.FAILED,
        StepStatus.WAITING: StepStatus.SKIPPED,
    },
    AnalysisStatus.CANCELLED: {
        StepStatus.RUNNING: StepStatus.CANCELLED,
        StepStatus.WAITING: StepStatus.CANCELLED,
    },
}


@dataclass(frozen=True)
class RunningAnalysis:
    """An analysis with a job, its case and that job, locked until the database step ends."""

    session: Session
    case: CaseRecord
    analysis: AnalysisRecord
    job: JobRecord

    def begin(self, step: Step) -> None:
        """Say that a step is running. After a crash, it may have been running before."""
        self._set(step, StepStatus.RUNNING)

    def finish(self, step: Step) -> None:
        """Say that a step is done."""
        self._set(step, StepStatus.DONE)

    def wait_for(self, step: Step) -> None:
        """Say that a step has yet to run, whatever an earlier try did."""
        self._set(step, StepStatus.WAITING)

    def end(
        self,
        status: AnalysisStatus,
        *,
        result: Result | None = None,
        explanation: str | None = None,
    ) -> None:
        """End the analysis. Only this does, so an analysis is never left half ended."""
        for record in self.analysis.steps:
            if after := UNFINISHED_STEPS[status].get(StepStatus(record.status)):
                self._set(Step(record.step), after)
        self.analysis.status = status
        self.analysis.finished_at = datetime.now(UTC)
        self.analysis.result = result
        self.analysis.explanation = explanation
        self.case.status = CaseStatus(status)
        # Without its job, a worker that is late can't save anything more.
        self.session.delete(self.job)

    def _set(self, step: Step, status: StepStatus) -> None:
        [record] = [record for record in self.analysis.steps if record.step == step]
        now = datetime.now(UTC)
        record.status = status
        if status == StepStatus.RUNNING:
            record.started_at, record.finished_at = now, None
        elif status in {StepStatus.DONE, StepStatus.FAILED}:
            record.finished_at = now
        else:
            record.started_at = record.finished_at = None


def _lock[Kind: Record](session: Session, kind: type[Kind], key: UUID) -> Kind | None:
    """Lock one row, and read it as it is now, even if it was read before."""
    return session.get(kind, key, with_for_update=True, populate_existing=True)


def lock_running(session: Session, case_id: UUID, analysis_id: UUID) -> RunningAnalysis | None:
    """Lock an analysis that still has a job, or return none if it has ended."""
    # Everyone locks in this order: case, analysis, job. In different orders, two programs could
    # each hold what the other waits for.
    case = _lock(session, CaseRecord, case_id)
    analysis = _lock(session, AnalysisRecord, analysis_id)
    job = _lock(session, JobRecord, analysis_id)
    if case is None or analysis is None or job is None:
        return None
    return RunningAnalysis(session, case, analysis, job)


def cancel_running(session: Session, case_id: UUID, analysis_id: UUID) -> None:
    """Cancel an analysis, or leave it as it is if it has ended already."""
    if running := lock_running(session, case_id, analysis_id):
        running.end(AnalysisStatus.CANCELLED)

"""What the API sends about one analysis. ADR 0008 says when each field is filled in."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from brainseg.database.records import (
    AnalysisRecord,
    Result,
    Step,
    StepRecord,
    StepStatus,
    UncertainReason,
)
from brainseg.releases.in_use import STAND_IN

WORTH_NAMING = {StepStatus.RUNNING, StepStatus.FAILED, StepStatus.CANCELLED}


class StepProgress(BaseModel):
    """One step, and where it has got to."""

    step: Step
    status: StepStatus


class ModelAnswer(BaseModel):
    """How sure one model is of each type. The three add up to 1."""

    model: Literal["radiomics", "densenet"]
    glioblastoma: float
    astrocytoma: float
    oligodendroglioma: float


class Analysis(BaseModel):
    """One analysis of a case, with the same fields at every status."""

    id: UUID
    release: int
    is_made_up: bool
    started_at: datetime
    finished_at: datetime | None
    steps: list[StepProgress]
    service_responding: bool
    outline_url: str | None
    volume_ml: float | None
    model_answers: list[ModelAnswer] | None
    result: Result | None
    confidence: float | None
    uncertain_because: UncertainReason | None
    size_limit_ml: float | None
    explanation: str | None


class PreviousAnalysis(BaseModel):
    """An earlier analysis that has a result, with enough to offer a link to it."""

    id: UUID
    release: int
    finished_at: datetime
    result: Result


def describe_previous(record: AnalysisRecord) -> PreviousAnalysis:
    """Turn an earlier analysis into a line of its case."""
    return PreviousAnalysis.model_validate(record, from_attributes=True)


def describe_analysis(record: AnalysisRecord) -> Analysis:
    """Turn a saved analysis into what the website receives."""
    answers = [ModelAnswer.model_validate(answer) for answer in record.model_answers or []]
    return Analysis(
        id=record.id,
        release=record.release,
        is_made_up=record.release == STAND_IN,
        started_at=record.started_at,
        finished_at=record.finished_at,
        steps=[
            StepProgress(step=Step(saved.step), status=StepStatus(saved.status))
            for saved in _in_order(record)
        ],
        # Workers don't report to us yet, so there is no silence to notice.
        service_responding=True,
        outline_url=_outline_url_of(record) if record.outline_id else None,
        volume_ml=record.volume_ml,
        model_answers=answers or None,
        result=Result(record.result) if record.result else None,
        confidence=record.confidence,
        uncertain_because=(
            UncertainReason(record.uncertain_because) if record.uncertain_because else None
        ),
        size_limit_ml=record.size_limit_ml,
        explanation=record.explanation,
    )


def _outline_url_of(record: AnalysisRecord) -> str:
    # An analysis never gets a second outline, so the same address always gives the same file.
    return f"/api/cases/{record.case_id}/analyses/{record.id}/outline"


def step_to_name(record: AnalysisRecord) -> Step | None:
    """Return the step that is running, or the one that failed or was cancelled."""
    named = (Step(saved.step) for saved in _in_order(record) if saved.status in WORTH_NAMING)
    return next(named, None)


def _in_order(record: AnalysisRecord) -> list[StepRecord]:
    order = list(Step)
    return sorted(record.steps, key=lambda saved: order.index(Step(saved.step)))

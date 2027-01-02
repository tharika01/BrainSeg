"""Find the analysis a case shows, which is always its newest, and the earlier ones."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, selectinload

from brainseg.database.records import AnalysisRecord, CaseRecord, CaseStatus


def newest_analysis(session: Session, case: CaseRecord) -> AnalysisRecord | None:
    """Return the analysis a case shows, or none for a draft."""
    return newest_analyses(session, [case]).get(case.id)


def newest_analyses(session: Session, cases: Sequence[CaseRecord]) -> dict[UUID, AnalysisRecord]:
    """Return the analysis each case shows, by case ID, however many cases there are."""
    # A draft whose scans were changed still has its earlier analyses, and shows none of them.
    started = [case.id for case in cases if case.status != CaseStatus.DRAFT]
    if not started:
        return {}
    newest_of_each = (
        select(AnalysisRecord)
        .where(AnalysisRecord.case_id.in_(started))
        .ext(distinct_on(AnalysisRecord.case_id))
        .order_by(AnalysisRecord.case_id, AnalysisRecord.started_at.desc())
        .options(selectinload(AnalysisRecord.steps))
    )
    return {analysis.case_id: analysis for analysis in session.scalars(newest_of_each)}


def earlier_results(
    session: Session, case: CaseRecord, newest: AnalysisRecord
) -> Sequence[AnalysisRecord]:
    """Return a case's earlier analyses that have a result, newest first."""
    return session.scalars(
        select(AnalysisRecord)
        .where(
            AnalysisRecord.case_id == case.id,
            AnalysisRecord.id != newest.id,
            AnalysisRecord.result.is_not(None),
        )
        .order_by(AnalysisRecord.started_at.desc())
    ).all()

"""Everything a case's page is told about its analyses."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from brainseg.api.analyses.change_scans import can_change_scans
from brainseg.api.analyses.newest import earlier_results, newest_analysis
from brainseg.api.analyses.service import can_rerun
from brainseg.database.records import AnalysisRecord, CaseRecord
from brainseg.workers.reports import is_service_responding


@dataclass(frozen=True)
class CaseAnalyses:
    """The analysis a case shows, the earlier ones with a result, and what the page can offer."""

    newest: AnalysisRecord | None = None
    earlier: Sequence[AnalysisRecord] = ()
    can_rerun: bool = False
    can_change_scans: bool = False
    service_responding: bool = True


# A draft shows no analysis, even if it had some before its scans were changed.
NO_ANALYSES = CaseAnalyses()


def analyses_of(session: Session, case: CaseRecord) -> CaseAnalyses:
    """Look up what the page shows about a case's analyses."""
    newest = newest_analysis(session, case)
    if newest is None:
        return NO_ANALYSES
    return CaseAnalyses(
        newest=newest,
        earlier=earlier_results(session, case, newest),
        can_rerun=can_rerun(session, case, newest),
        can_change_scans=can_change_scans(case),
        service_responding=is_service_responding(session, newest),
    )

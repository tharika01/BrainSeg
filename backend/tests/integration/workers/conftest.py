"""Cases that wait for a worker, saved directly so no test spends time on uploads it ignores."""

from collections.abc import Callable

import pytest

from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisStatus,
    CaseRecord,
    CaseStatus,
    Queue,
    Step,
    StepRecord,
    StepStatus,
)
from brainseg.workers.queue import JobQueue, add_job
from tests.helpers.analyzing import saved_analyses


@pytest.fixture
def jobs(db: Database) -> JobQueue:
    return JobQueue(db, Queue.OUTLINE)


@pytest.fixture
def wait_in_line(db: Database) -> Callable[..., AnalysisRecord]:
    """Return a way to queue one more analysis, without scans."""

    def queue_one(release: int = 1) -> AnalysisRecord:
        case = CaseRecord.blank(LOCAL_USER)
        case.is_blank, case.status = False, CaseStatus.ANALYZING
        analysis = AnalysisRecord(
            id=case.id,
            case_id=case.id,
            release=release,
            status=AnalysisStatus.ANALYZING,
            started_at=case.created_at,
            steps=[StepRecord(step=step, status=StepStatus.WAITING) for step in Step],
        )
        with db.transaction("Not used") as session:
            session.add(case)
            session.flush()
            session.add(analysis)
            session.flush()
            add_job(session, analysis.id, Queue.OUTLINE)
        return analysis

    return queue_one


@pytest.fixture
def the_analysis(db: Database) -> Callable[[], AnalysisRecord]:
    """Return a way to read the only analysis as it is now."""

    def read() -> AnalysisRecord:
        [analysis] = saved_analyses(db)
        return analysis

    return read

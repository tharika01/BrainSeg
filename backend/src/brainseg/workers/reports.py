"""Workers say that they are alive, so the page can tell a long wait from a worker that is gone.

Each kind of worker shares one row, because a case needs any worker of a kind, not a certain one.
Nobody removes a stopped worker's report. It grows old, and a minute later it counts for nothing.
"""

from datetime import timedelta

from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, JobRecord, Queue, WorkerReportRecord
from brainseg.workers.queue import CLOCK, NOT_REACHED

SILENT_AFTER = timedelta(minutes=1)


def report_alive(db: Database, queue: Queue) -> None:
    """Say that a worker of this kind is alive now, by Postgres's clock."""
    now = {"reported_at": CLOCK}
    with db.transaction(NOT_REACHED) as session:
        session.execute(
            insert(WorkerReportRecord)
            .values(queue=queue, **now)
            .on_conflict_do_update(index_elements=[WorkerReportRecord.queue], set_=now)
        )


def is_service_responding(session: Session, analysis: AnalysisRecord) -> bool:
    """Say whether the kind of worker an analysis needs now has reported in the last minute."""
    was_heard = exists().where(
        WorkerReportRecord.queue == JobRecord.queue,
        WorkerReportRecord.reported_at > CLOCK - SILENT_AFTER,
    )
    # An analysis that has ended has no job, so it needs no worker.
    is_stuck = exists().where(JobRecord.analysis_id == analysis.id, ~was_heard)
    return not session.scalar(select(is_stuck))

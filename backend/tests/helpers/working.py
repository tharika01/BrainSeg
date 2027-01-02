"""Workers with stand-in models: they answer at once, and everything else about them is real."""

from collections.abc import Callable
from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import update

from brainseg.database.connection import Database
from brainseg.database.records import JobRecord, Queue, Result, WorkerReportRecord
from brainseg.file_store.store import FileStore
from brainseg.releases.decision import TUMOR_TYPES, Confidences, Rule
from brainseg.releases.models import FindTumor, IdentifyType, TypeModels
from brainseg.scan_files.hospital_scans import Outline, Volume
from brainseg.workers.loop import Worker
from brainseg.workers.outline_worker import OutlineWork
from brainseg.workers.queue import CLOCK, JobQueue
from brainseg.workers.reports import report_alive
from brainseg.workers.type_worker import TypeWork

# 30 × 20 × 10 points, so 6 ml.
MARKED = np.s_[100:130, 110:130, 70:80]


def small_tumor(volumes: Volume) -> Outline:
    outline = np.zeros(volumes.shape[1:], dtype=np.bool_)
    outline[MARKED] = True
    return outline


def brightest_points(volumes: Volume) -> Outline:
    """Outline exactly the mark of a made-up head that has one."""
    first = volumes[0]
    return np.asarray(first == first.max(), dtype=np.bool_)


def no_tumor(volumes: Volume) -> Outline:
    return np.zeros(volumes.shape[1:], dtype=np.bool_)


def outline_worker(
    db: Database, files: FileStore, find_tumor: FindTumor = small_tumor
) -> Worker[FindTumor]:
    """Return the real outline worker, with the same model for every release."""
    return Worker(JobQueue(db, Queue.OUTLINE), lambda _: find_tumor, OutlineWork(files))


def sure(kind: str, confidence: float = 0.9) -> Confidences:
    """Return an answer that points to one type and splits the rest evenly."""
    rest = (1 - confidence) / 2
    return {each: confidence if each == Result(kind) else rest for each in TUMOR_TYPES}


def answering(answer: Confidences, first: Callable[[], object] = lambda: None) -> IdentifyType:
    """Return a type model that always says the same, after something else happens."""

    def identify(_: Volume, __: Outline) -> Confidences:
        first()
        return answer

    return identify


def type_models(
    radiomics: Confidences,
    densenet: Confidences,
    size_limit_ml: float = 2,
    first: Callable[[], object] = lambda: None,
) -> TypeModels:
    """Return two models, with a rule that names every type from 0.7."""
    rule = Rule(dict.fromkeys(TUMOR_TYPES, 0.7), size_limit_ml)
    return TypeModels(answering(radiomics, first), answering(densenet), rule)


def type_worker(db: Database, files: FileStore, models: TypeModels) -> Worker[TypeModels]:
    """Return the real type worker, with the same models for every release."""
    return Worker(JobQueue(db, Queue.TYPE), lambda _: models, TypeWork(files))


def failing(times: int, secret: str = "") -> FindTumor:
    """Return a model that fails so many times, then works."""
    left = [RuntimeError(secret) for _ in range(times)]

    def find_tumor(volumes: Volume) -> Outline:
        if left:
            raise left.pop()
        return small_tumor(volumes)

    return find_tumor


def doing_first(act: Callable[[], object], then: FindTumor = small_tumor) -> FindTumor:
    """Return a model during which something else happens."""

    def find_tumor(volumes: Volume) -> Outline:
        act()
        return then(volumes)

    return find_tumor


def let_loans_run_out(db: Database) -> None:
    """Pretend a minute passed without a renewal, as when a computer sleeps."""
    with db.transaction("Not used") as session:
        ended = CLOCK - timedelta(seconds=1)
        session.execute(
            update(JobRecord).where(JobRecord.loan_ends_at.is_not(None)).values(loan_ends_at=ended)
        )


def report_from(db: Database, *queues: Queue) -> None:
    """Report as running workers of these kinds do every few seconds."""
    for queue in queues:
        report_alive(db, queue)


def last_report(db: Database, queue: Queue) -> datetime | None:
    """Return when a worker of this kind last reported, if one ever did."""
    with db.transaction("Not used") as session:
        report = session.get(WorkerReportRecord, queue)
        return report.reported_at if report else None


def let_reports_age(db: Database, seconds: float) -> None:
    """Pretend that this much time has passed without another report."""
    with db.transaction("Not used") as session:
        earlier = WorkerReportRecord.reported_at - timedelta(seconds=seconds)
        session.execute(update(WorkerReportRecord).values(reported_at=earlier))

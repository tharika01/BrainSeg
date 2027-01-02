"""Workers with stand-in models: they answer at once, and everything else about them is real."""

from collections.abc import Callable
from datetime import timedelta

import numpy as np
from sqlalchemy import func, update

from brainseg.database.connection import Database
from brainseg.database.records import JobRecord, Queue
from brainseg.file_store.store import FileStore
from brainseg.releases.models import FindTumor
from brainseg.scan_files.hospital_scans import Outline, Volume
from brainseg.workers.loop import Worker
from brainseg.workers.outline_worker import OutlineWork
from brainseg.workers.queue import JobQueue

# 30 × 20 × 10 points, so 6 ml.
MARKED = np.s_[100:130, 110:130, 70:80]


def small_tumor(volumes: Volume) -> Outline:
    outline = np.zeros(volumes.shape[1:], dtype=np.bool_)
    outline[MARKED] = True
    return outline


def no_tumor(volumes: Volume) -> Outline:
    return np.zeros(volumes.shape[1:], dtype=np.bool_)


def outline_worker(
    db: Database, files: FileStore, find_tumor: FindTumor = small_tumor
) -> Worker[FindTumor]:
    """Return the real outline worker, with the same model for every release."""
    return Worker(JobQueue(db, Queue.OUTLINE), lambda _: find_tumor, OutlineWork(files))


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
        ended = func.clock_timestamp() - timedelta(seconds=1)
        session.execute(
            update(JobRecord).where(JobRecord.loan_ends_at.is_not(None)).values(loan_ends_at=ended)
        )

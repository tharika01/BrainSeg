"""Run a real worker in a process of its own, with a stand-in model, to stop or kill it."""

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from brainseg.database.connection import Database
from brainseg.database.records import Queue
from brainseg.file_store.store import FileStore
from brainseg.workers import loop
from brainseg.workers.outline_worker import OutlineWork
from brainseg.workers.queue import LOAN, JobQueue
from brainseg.workers.stopping import run_until_stopped
from tests.helpers.dying import die, die_at
from tests.helpers.working import (
    doing_first,
    outline_worker,
    sure,
    type_models,
    type_worker,
)

# What happens while the model runs.
ENDLESS = "the model never finishes"
QUICK = "the model takes half a second"
DURING_THE_MODEL = "while the model runs"
# Steps of the worker itself. It dies just before or just after them.
MOMENTS: dict[str, tuple[object, str, bool]] = {
    "before the outline file is saved": (FileStore, "save", False),
    "after the outline file is saved": (FileStore, "save", True),
    "after the outline's record is saved": (OutlineWork, "_save", True),
}


@contextmanager
def worker_process(
    db: Database,
    files: FileStore,
    what: str = ENDLESS,
    queue: Queue = Queue.OUTLINE,
    loan: timedelta = LOAN,
) -> Iterator[subprocess.Popen[bytes]]:
    """Start a worker. A short loan shows what a crash leads to without waiting for a minute."""
    url = db.engine.url.render_as_string(hide_password=False)
    given = json.dumps([url, str(files.root), what, queue, loan.total_seconds()])
    worker = subprocess.Popen([sys.executable, "-m", __name__, given])  # noqa: S603 (our own module)
    try:
        yield worker
    finally:
        worker.kill()
        worker.wait()


def run_until_it_dies(
    what: str, db: Database, files: FileStore, queue: Queue, loan: timedelta
) -> None:
    with worker_process(db, files, what, queue, loan) as worker:
        assert worker.wait(timeout=30) == -signal.SIGKILL


def models_run_by(files: FileStore) -> list[str]:
    """Name the process behind each time a quick model ran."""
    return (files.root / "runs").read_text().split()


def _act_for(what: str, root: Path) -> Callable[[], None]:
    def take_half_a_second() -> None:
        with (root / "runs").open("a") as runs:
            runs.write(f"{os.getpid()}\n")
        time.sleep(0.5)

    acts = {ENDLESS: lambda: time.sleep(600), QUICK: take_half_a_second, DURING_THE_MODEL: die}
    return acts.get(what, lambda: None)


def main(url: str, root: str, what: str, queue: str, loan: float) -> None:
    db, files = Database(url), FileStore(Path(root))
    act = _act_for(what, files.root)
    if what in MOMENTS:
        owner, name, afterwards = MOMENTS[what]
        die_at(owner, name, afterwards=afterwards)
    # As often, for the length of the loan, as the real ones.
    loop.LOOK_EVERY = loop.RENEW_EVERY = loop.REPORT_EVERY = loan / 12
    jobs = JobQueue(db, Queue(queue), timedelta(seconds=loan))
    if jobs.queue == Queue.OUTLINE:
        outlining = outline_worker(db, files, doing_first(act))
        outlining.jobs = jobs
        run_until_stopped(outlining)
    else:
        answer = sure("glioblastoma")
        typing = type_worker(db, files, type_models(answer, answer, first=act))
        typing.jobs = jobs
        run_until_stopped(typing)


if __name__ == "__main__":
    # A shell makes background programs ignore Ctrl-C, and so would tests started that way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    main(*json.loads(sys.argv[1]))

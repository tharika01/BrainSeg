"""Run the real outline worker in a process of its own, with a model that never finishes."""

import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from brainseg.database.connection import Database
from brainseg.file_store.store import FileStore
from brainseg.workers.stopping import run_until_stopped
from tests.helpers.working import doing_first, outline_worker


@contextmanager
def worker_process(db: Database, files: FileStore) -> Iterator[subprocess.Popen[bytes]]:
    url = db.engine.url.render_as_string(hide_password=False)
    worker = subprocess.Popen([sys.executable, "-m", __name__, url, str(files.root)])  # noqa: S603 (our own module)
    try:
        yield worker
    finally:
        worker.kill()
        worker.wait()


if __name__ == "__main__":
    # A shell makes background programs ignore Ctrl-C, and so would tests started that way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    database_url, root = sys.argv[1:]
    endless = doing_first(lambda: time.sleep(600))
    run_until_stopped(outline_worker(Database(database_url), FileStore(Path(root)), endless))

"""Run the real API, and kill it at one chosen moment, as a power cut would."""

import os
import signal
import socket
import sys
from collections.abc import Callable
from pathlib import Path

import uvicorn

from brainseg.api.main import app
from brainseg.api.scans import uploads
from brainseg.database.connection import Database, database
from brainseg.file_store.store import FileStore, file_store

MOMENTS: dict[str, tuple[object, str, bool]] = {
    "before the file is checked": (uploads, "check", False),
    "before the files are saved": (FileStore, "save", False),
    "after the files are saved": (FileStore, "save", True),
    "after the record is saved": (FileStore, "delete", False),
}


def die_at(moment: str) -> None:
    """Replace one step with a sudden end, before or after the step does its work."""
    owner, name, afterwards = MOMENTS[moment]
    step: Callable[..., object] = getattr(owner, name)

    def die(*given: object) -> None:
        if afterwards:
            step(*given)
        # Nothing can catch this, so no tidying up happens either.
        os.kill(os.getpid(), signal.SIGKILL)

    setattr(owner, name, die)


def main(moment: str, connection: str, url: str, root: str) -> None:
    """Answer on a connection the test has already opened."""
    die_at(moment)
    app.dependency_overrides[database] = lambda: Database(url)
    app.dependency_overrides[file_store] = lambda: FileStore(Path(root))
    config = uvicorn.Config(app, log_level="error", lifespan="off")
    uvicorn.Server(config).run(sockets=[socket.socket(fileno=int(connection))])


if __name__ == "__main__":
    main(*sys.argv[1:])

"""Run the real API, and kill it at one chosen moment, as a crash would."""

import os
import signal
import socket
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import httpx2
import uvicorn
from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg

from brainseg.api.main import app
from brainseg.api.scans import uploads
from brainseg.database.connection import Database, database
from brainseg.file_store.store import FileStore, file_store

MOMENTS: dict[str, tuple[object, str, bool]] = {
    "before the file is checked": (uploads, "check", False),
    "before the files are saved": (FileStore, "save", False),
    "after the files are saved": (FileStore, "save", True),
    "after the record is saved": (FileStore, "delete", False),
    # Every record has been sent to Postgres by then, and only this step makes them count.
    "before the start is saved": (PGDialect_psycopg, "do_commit", False),
    "after the start is saved": (PGDialect_psycopg, "do_commit", True),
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


def run_until_it_dies(
    moment: str, db: Database, files: FileStore, act: Callable[[httpx2.Client], None]
) -> None:
    """Start the server in a process of its own, and do something that kills it."""
    url = db.engine.url.render_as_string(hide_password=False)
    with socket.create_server(("127.0.0.1", 0)) as door:
        command = [sys.executable, "-m", __name__, moment, str(door.fileno()), url]
        server = subprocess.Popen([*command, str(files.root)], pass_fds=[door.fileno()])  # noqa: S603 (our own module)
        address = f"http://127.0.0.1:{door.getsockname()[1]}"
        try:
            with httpx2.Client(base_url=address, timeout=20) as client:
                act(client)
                assert server.wait(timeout=20) == -signal.SIGKILL
        finally:
            server.kill()


def main(moment: str, connection: str, url: str, root: str) -> None:
    """Answer on a connection the test has already opened."""
    die_at(moment)
    app.dependency_overrides[database] = lambda: Database(url)
    app.dependency_overrides[file_store] = lambda: FileStore(Path(root))
    config = uvicorn.Config(app, log_level="error", lifespan="off")
    uvicorn.Server(config).run(sockets=[socket.socket(fileno=int(connection))])


if __name__ == "__main__":
    main(*sys.argv[1:])

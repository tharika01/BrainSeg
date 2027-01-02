"""Reach Postgres, where cases, scans and later the queues are kept."""

import logging
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as NoFreeConnectionError
from sqlalchemy.orm import DeclarativeBase, Session

from brainseg.errors import StorageUnavailableError
from brainseg.paths import ENV_FILE

log = logging.getLogger(__name__)

MIGRATIONS = Path(__file__).parent / "migrations"
# Someone is waiting for the reply, so give up rather than hang.
PATIENCE = {
    "connect_timeout": 5,
    "options": "-c timezone=utc -c lock_timeout=10s -c statement_timeout=10s",
}


class MissingPasswordError(Exception):
    """There is no password for Postgres in .env or the environment."""


def address() -> URL:
    """Say where our Postgres is and how to sign in. The password comes from .env."""
    password = os.environ.get("POSTGRES_PASSWORD") or dotenv_values(ENV_FILE).get(
        "POSTGRES_PASSWORD"
    )
    if not password:
        raise MissingPasswordError("POSTGRES_PASSWORD is missing. To write .env: make database")
    return URL.create("postgresql+psycopg", "brainseg", password, "127.0.0.1", 5712, "brainseg")


class Record(DeclarativeBase):
    """The base of every table."""


class Database:
    """One Postgres database, and a way to change it safely."""

    def __init__(self, url: str | URL) -> None:
        # hide_parameters keeps what people typed, such as a case's name, out of the logs.
        self.engine = create_engine(
            url, connect_args=PATIENCE, hide_parameters=True, pool_pre_ping=True, pool_timeout=5
        )

    @contextmanager
    def transaction(self, failure: str) -> Iterator[Session]:
        """Save everything inside together, or nothing. Say `failure` if Postgres can't be used."""
        try:
            with Session(self.engine, expire_on_commit=False) as session, session.begin():
                yield session
        except (OperationalError, InterfaceError, NoFreeConnectionError) as error:
            log.warning("Postgres could not be used: %s", type(error.__cause__ or error).__name__)
            raise StorageUnavailableError(failure) from error


@cache
def database() -> Database:
    """Return the database this copy of the API uses."""
    return Database(address())


def migrations(url: str | URL) -> Config:
    """Describe where the migrations are and which database they change."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["url"] = url
    return config


def main() -> int:
    """Bring the database's tables up to date."""
    try:
        command.upgrade(migrations(address()), "head")
    except OperationalError as error:
        refused = "password authentication failed" in str(error.orig)
        reason = (
            "Postgres refused the password in .env. See 'The database password' in README.md"
            if refused
            else "Postgres isn't answering. Start it with: make database"
        )
        log.error(reason)  # noqa: TRY400 (a traceback would hide the reason)
        return 1
    log.info("The database is up to date")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())

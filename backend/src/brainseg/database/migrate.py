"""Bring the database's tables up to date: make migrate."""

import logging
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL
from sqlalchemy.exc import OperationalError

from brainseg.database.connection import address

log = logging.getLogger(__name__)

MIGRATIONS = Path(__file__).parent / "migrations"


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

import logging

import pytest
from alembic import command
from sqlalchemy import select, text

from brainseg import database
from brainseg.cases.records import CaseRecord
from brainseg.database import Database, migrations
from brainseg.errors import StorageUnavailableError

NOBODY_LISTENS_HERE = "postgresql+psycopg://brainseg:brainseg@127.0.0.1:1/brainseg"


def test_the_migrations_build_the_tables_the_code_expects(db: Database) -> None:
    command.check(migrations(db.engine.url.render_as_string(hide_password=False)))


def test_a_failure_inside_a_transaction_saves_nothing(db: Database) -> None:
    def save_then_fail() -> None:
        with db.transaction("Not used") as session:
            session.execute(text("CREATE TABLE half_done ()"))
            raise ValueError("stopped halfway")

    with pytest.raises(ValueError, match="halfway"):
        save_then_fail()

    with db.transaction("Not used") as session:
        assert session.scalar(text("SELECT to_regclass('half_done')")) is None


def test_a_database_that_does_not_answer_gives_the_named_failure() -> None:
    with (
        pytest.raises(StorageUnavailableError) as refusal,
        Database(NOBODY_LISTENS_HERE).transaction("We couldn't do it.") as session,
    ):
        session.scalar(select(CaseRecord))

    assert refusal.value.reply.message == "We couldn't do it."


def test_migrating_without_postgres_says_how_to_start_it(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    config = migrations(NOBODY_LISTENS_HERE)
    monkeypatch.setattr(database, "migrations", lambda: config)

    with caplog.at_level(logging.ERROR):
        assert database.main() == 1

    assert "make database" in caplog.text

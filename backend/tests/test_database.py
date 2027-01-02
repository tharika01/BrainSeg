import logging
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import select, text

from brainseg.database import connection, migrate
from brainseg.database.connection import Database, MissingPasswordError, address
from brainseg.database.migrate import migrations
from brainseg.database.records import CaseRecord
from brainseg.errors import StorageUnavailableError

NOBODY_LISTENS_HERE = "postgresql+psycopg://brainseg:brainseg@127.0.0.1:1/brainseg"


def test_the_migrations_build_the_tables_the_code_expects(db: Database) -> None:
    command.check(migrations(db.engine.url))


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
    monkeypatch.setattr(migrate, "migrations", lambda _: config)

    with caplog.at_level(logging.ERROR):
        assert migrate.main() == 1

    assert "make database" in caplog.text


def test_a_wrong_password_is_named_as_the_reason(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("POSTGRES_PASSWORD", "not-the-password")

    with caplog.at_level(logging.ERROR):
        assert migrate.main() == 1

    assert "refused the password" in caplog.text
    assert "not-the-password" not in caplog.text


def test_the_password_comes_from_the_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.setattr(connection, "ENV_FILE", tmp_path / ".env")
    (tmp_path / ".env").write_text("POSTGRES_PASSWORD=p@ss/word\n")

    assert ":p%40ss%2Fword@127.0.0.1" in address().render_as_string(hide_password=False)


def test_a_missing_password_says_how_to_make_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.setattr(connection, "ENV_FILE", tmp_path / ".env")

    with pytest.raises(MissingPasswordError, match="make database"):
        address()

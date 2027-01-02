"""The migrations, which bring a database up to date."""

import logging

import pytest
from alembic import command

from brainseg.database import migrate
from brainseg.database.connection import Database
from brainseg.database.migrate import migrations
from tests.helpers.cases import NOBODY_LISTENS_HERE


def test_the_migrations_build_the_tables_the_code_expects(db: Database) -> None:
    command.check(migrations(db.engine.url))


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

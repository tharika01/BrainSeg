"""Put the models for trying the app in use."""

import logging

import pytest

from brainseg.database.connection import Database
from brainseg.releases import stand_in
from brainseg.releases.in_use import find_in_use
from tests.helpers.analyzing import use_release


def in_use(db: Database) -> int | None:
    with db.transaction("Not used") as session:
        return find_in_use(session)


@pytest.fixture(autouse=True)
def test_database(db: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stand_in, "database", lambda: db)


@pytest.mark.parametrize(("name", "release"), [("stand-in", 0), ("trial", -1)])
def test_they_replace_the_release_in_use(
    db: Database, monkeypatch: pytest.MonkeyPatch, name: str, release: int
) -> None:
    monkeypatch.setenv("BRAINSEG_STAND_IN", "1")
    use_release(db, 2)

    assert stand_in.main([name]) == 0

    assert in_use(db) == release
    monkeypatch.delenv("BRAINSEG_STAND_IN")
    assert in_use(db) is None


@pytest.mark.parametrize("arguments", [[], ["real"]])
def test_it_asks_which_models(
    db: Database,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    arguments: list[str],
) -> None:
    monkeypatch.setenv("BRAINSEG_STAND_IN", "1")

    assert stand_in.main(arguments) == 1

    assert "trial or stand-in" in caplog.text
    assert in_use(db) is None


@pytest.mark.parametrize("value", [None, "", "0", "yes"])
def test_it_refuses_unless_this_computer_allows_them(
    db: Database,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    value: str | None,
) -> None:
    monkeypatch.delenv("BRAINSEG_STAND_IN", raising=False)
    if value is not None:
        monkeypatch.setenv("BRAINSEG_STAND_IN", value)
    use_release(db, 2)

    with caplog.at_level(logging.ERROR):
        assert stand_in.main(["trial"]) == 1

    assert "export BRAINSEG_STAND_IN=1" in caplog.text
    assert in_use(db) == 2


def test_nothing_is_in_use_until_someone_says_so(db: Database) -> None:
    assert in_use(db) is None

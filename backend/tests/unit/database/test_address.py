from pathlib import Path

import pytest

from brainseg.database import connection
from brainseg.database.connection import MissingPasswordError, address


@pytest.fixture(autouse=True)
def env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Use a temporary .env, so this computer's own password plays no part."""
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.setattr(connection, "ENV_FILE", tmp_path / ".env")
    return tmp_path / ".env"


def test_the_password_comes_from_the_env_file(env_file: Path) -> None:
    env_file.write_text("POSTGRES_PASSWORD=p@ss/word\n")

    assert ":p%40ss%2Fword@127.0.0.1" in address().render_as_string(hide_password=False)


def test_a_missing_password_says_how_to_make_one() -> None:
    with pytest.raises(MissingPasswordError, match="make database"):
        address()

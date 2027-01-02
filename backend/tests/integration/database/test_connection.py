import pytest
from sqlalchemy import select, text

from brainseg.database.connection import Database
from brainseg.database.records import CaseRecord
from brainseg.storage_errors import StorageUnavailableError
from tests.helpers.cases import NOBODY_LISTENS_HERE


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

    assert refusal.value.message == "We couldn't do it."

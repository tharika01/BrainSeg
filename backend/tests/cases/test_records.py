from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from brainseg.database.connection import Database
from brainseg.database.records import CaseRecord


def save(db: Database, *cases: CaseRecord) -> None:
    with db.transaction("The test database can't be used") as session:
        session.add_all(cases)


def test_an_owner_can_have_one_blank_case_and_many_used_ones(db: Database) -> None:
    owner = uuid4()
    used = [CaseRecord.blank(owner), CaseRecord.blank(owner)]
    for case in used:
        case.is_blank = False
    save(db, CaseRecord.blank(owner), CaseRecord.blank(uuid4()), *used)

    with pytest.raises(IntegrityError, match="one_blank_case_per_owner"):
        save(db, CaseRecord.blank(owner))


def test_a_status_outside_the_fixed_list_is_rejected(db: Database) -> None:
    case = CaseRecord.blank(uuid4())
    case.status = "paused"

    with pytest.raises(IntegrityError, match="known_status"):
        save(db, case)

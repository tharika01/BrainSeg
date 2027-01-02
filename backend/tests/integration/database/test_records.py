from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from brainseg.database.connection import Database, Record
from brainseg.database.records import AnalysisRecord, AnalysisStatus, CaseRecord, ReleaseInUseRecord

NOW = datetime(2027, 1, 1, tzinfo=UTC)


def save(db: Database, *records: Record) -> None:
    with db.transaction("The test database can't be used") as session:
        session.add_all(records)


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


def analysis_of(case: CaseRecord, status: AnalysisStatus) -> AnalysisRecord:
    return AnalysisRecord(id=uuid4(), case_id=case.id, release=1, status=status, started_at=NOW)


def test_a_case_can_have_one_running_analysis_and_many_ended_ones(db: Database) -> None:
    case = CaseRecord.blank(uuid4())
    save(db, case)
    ended = [analysis_of(case, AnalysisStatus.FAILED) for _ in range(2)]
    save(db, *ended, analysis_of(case, AnalysisStatus.ANALYZING))

    with pytest.raises(IntegrityError, match="one_running_analysis_per_case"):
        save(db, analysis_of(case, AnalysisStatus.ANALYZING))


def test_only_one_release_can_be_in_use(db: Database) -> None:
    save(db, ReleaseInUseRecord(is_only_row=True, release=1, chosen_at=NOW))

    with pytest.raises(IntegrityError, match="one_release_in_use"):
        save(db, ReleaseInUseRecord(is_only_row=False, release=2, chosen_at=NOW))


def test_an_unknown_reason_for_uncertain_is_rejected(db: Database) -> None:
    case = CaseRecord.blank(uuid4())
    save(db, case)
    analysis = analysis_of(case, AnalysisStatus.DONE)
    analysis.uncertain_because = "a_bad_feeling"

    with pytest.raises(IntegrityError, match="known_uncertain_reason"):
        save(db, analysis)

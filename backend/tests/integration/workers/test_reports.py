"""When the page says that the analysis service isn't responding."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisRecord, Queue
from brainseg.workers.reports import is_service_responding, report_alive
from tests.helpers.working import last_report, let_reports_age, report_from


def responds(db: Database, analysis: AnalysisRecord) -> bool:
    with db.transaction("Not used") as session:
        return is_service_responding(session, analysis)


def test_a_worker_is_gone_after_a_minute_of_silence(
    db: Database, wait_in_line: Callable[[], AnalysisRecord]
) -> None:
    analysis = wait_in_line()
    report_from(db, *Queue)
    let_reports_age(db, 50)
    assert responds(db, analysis)

    let_reports_age(db, 11)
    assert not responds(db, analysis)


def test_one_worker_of_a_kind_is_enough(
    db: Database, wait_in_line: Callable[[], AnalysisRecord]
) -> None:
    analysis = wait_in_line()
    report_from(db, Queue.OUTLINE)
    let_reports_age(db, 61)
    before = last_report(db, Queue.OUTLINE)

    with ThreadPoolExecutor(4) as workers:
        list(workers.map(lambda _: report_alive(db, Queue.OUTLINE), range(8)))

    assert before
    after = last_report(db, Queue.OUTLINE)
    assert after
    assert after > before
    assert responds(db, analysis)

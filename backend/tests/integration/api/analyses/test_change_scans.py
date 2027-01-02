import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import Any
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from brainseg.api.main import app
from brainseg.api.scans.cleanup import clean_up
from brainseg.database.connection import Database, database
from brainseg.database.records import AnalysisRecord, AnalysisScanRecord
from brainseg.file_store.places import OUTLINE
from brainseg.file_store.store import FileStore
from tests.helpers.analyzing import saved_analyses, saved_jobs, start, use_release
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case
from tests.helpers.overlapping import overlap
from tests.helpers.uploading import add, good_scan, make_older, saved_files, saved_scans
from tests.helpers.working import doing_first, failing, no_tumor, outline_worker

scenarios("change_scans.feature")

NEW_T2 = good_scan(8)
Send = Callable[[], httpx2.Response]


def change_scans(api: TestClient, case_id: str) -> httpx2.Response:
    return api.post(f"/api/cases/{case_id}/change-scans")


def open_case(api: TestClient, case_id: str) -> dict[str, Any]:
    case: dict[str, Any] = api.get(f"/api/cases/{case_id}").json()
    return case


def used_by(db: Database, analysis: AnalysisRecord) -> dict[str, tuple[str, str]]:
    """Return the ID and fingerprint of each scan an analysis used."""
    with db.transaction("Not used") as session:
        query = select(AnalysisScanRecord).where(AnalysisScanRecord.analysis_id == analysis.id)
        return {
            scan.scan_type: (str(scan.scan_id), scan.fingerprint) for scan in session.scalars(query)
        }


def in_the_case(db: Database) -> dict[str, tuple[str, str]]:
    """Return the ID and fingerprint of each scan in the case now."""
    return {scan.scan_type: (str(scan.id), scan.fingerprint) for scan in saved_scans(db)}


@pytest.fixture
def send(api: TestClient, story: Story) -> dict[str, Send]:
    """Return what each button sends, by its name."""
    address = f"/api/cases/{story.case_id}"
    return {
        "Change scans": lambda: api.post(f"{address}/change-scans"),
        "Start analysis": lambda: api.post(f"{address}/analyze"),
        "Delete": lambda: api.delete(address),
        "replace the T2 scan": lambda: add(api, story.case_id, "t2", NEW_T2),
    }


@given("my analysis failed")
def analysis_failed(api: TestClient, db: Database, files: FileStore, story: Story) -> None:
    assert start(api, story.case_id) == (202, None)
    worker = outline_worker(db, files, failing(3))
    while worker.do_next():
        pass
    story.replies.append(api.get(f"/api/cases/{story.case_id}"))
    assert story.reply.json()["status"] == "failed"


@given("my analysis found a tumor and I cancelled it")
@given("my next analysis found a tumor and I cancelled it")
def cancelled_with_outline(api: TestClient, db: Database, files: FileStore, story: Story) -> None:
    assert start(api, story.case_id) == (202, None)
    assert outline_worker(db, files).do_next()
    story.replies.append(api.post(f"/api/cases/{story.case_id}/cancel"))
    assert story.reply.json()["analysis"]["outline_url"]


@given("my analysis gave a result")
def gave_a_result(api: TestClient, db: Database, files: FileStore, story: Story) -> None:
    assert start(api, story.case_id) == (202, None)
    assert outline_worker(db, files, no_tumor).do_next()
    assert open_case(api, story.case_id)["status"] == "done"


@given("its files can't be deleted for now")
def files_stay(monkeypatch: pytest.MonkeyPatch) -> None:
    left = [False]
    delete = FileStore.delete
    monkeypatch.setattr(FileStore, "delete", lambda *given: left.pop() if left else delete(*given))


@given("I chose Change scans")
@when("I choose Change scans")
def press_change_scans(api: TestClient, story: Story) -> None:
    story.replies.append(change_scans(api, story.case_id or str(uuid4())))


@when("I replace the T2 scan")
def replace_t2(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t2", NEW_T2))


@when("I take out the T2 scan")
def remove_t2(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}/scans/t2").status_code == 204


@when(
    parsers.re(
        r"I (?:press |choose |)(?P<first>.+) and, at the same moment, (?:choose |)(?P<second>.+)"
    )
)
def at_the_same_moment(
    db: Database, story: Story, send: dict[str, Send], first: str, second: str
) -> None:
    story.replies += overlap(db, send[first], send[second])


@when("the worker saves its outline at the moment I change the scans of the cancelled case")
def worker_is_late(
    api: TestClient, db: Database, files: FileStore, story: Story, send: dict[str, Send]
) -> None:
    has_outline, may_save = Event(), Event()

    def wait_to_save() -> None:
        has_outline.set()
        assert may_save.wait(10)

    with ThreadPoolExecutor(1) as computer:
        working = computer.submit(outline_worker(db, files, doing_first(wait_to_save)).do_next)
        assert has_outline.wait(10)
        api.post(f"/api/cases/{story.case_id}/cancel")

        def save() -> bool:
            may_save.set()
            return working.result()

        changed, did_work = overlap(db, send["Change scans"], save)
    assert did_work
    story.replies.append(changed)


@when("I cancel, change a scan and start again while the worker is busy")
def start_again_meanwhile(
    api: TestClient, db: Database, files: FileStore, story: Story, send: dict[str, Send]
) -> None:
    def act() -> None:
        api.post(f"/api/cases/{story.case_id}/cancel")
        for button in ("Change scans", "replace the T2 scan", "Start analysis"):
            story.replies.append(send[button]())

    assert outline_worker(db, files, doing_first(act)).do_next()


@then("the case is a draft with the same four scans")
def same_four_scans(api: TestClient, db: Database, story: Story) -> None:
    is_a_draft(api, story.case_id, story.reply)
    first, *_ = sorted(saved_analyses(db), key=lambda analysis: analysis.started_at)
    assert in_the_case(db) == used_by(db, first)


def is_a_draft(api: TestClient, case_id: str, reply: httpx2.Response) -> None:
    """The reply, the case's own page and the list agree, and none shows the old analysis."""
    assert reply.status_code == 200
    case = reply.json()
    assert (case["status"], case["analysis"]) == ("draft", None)
    assert (case["missing_scans"], case["scan_problems"]) == ([], [])
    assert (case["can_change_scans"], case["can_add_sample"]) == (False, False)
    assert open_case(api, case_id) == case
    [row] = api.get("/api/cases").json()["cases"]
    assert (row["status"], row["scan_count"]) == ("draft", 4)
    assert (row["current_step"], row["result"]) == (None, None)


@then("the case is a draft with the new T2 scan")
def draft_with_new_t2(api: TestClient, db: Database, story: Story) -> None:
    assert [reply.status_code for reply in story.replies[-2:]] == [200, 200]
    case = open_case(api, story.case_id)
    assert (case["status"], case["analysis"]) == ("draft", None)
    [analysis] = saved_analyses(db)
    used, now = used_by(db, analysis), in_the_case(db)
    assert now.pop("t2") != used.pop("t2")
    assert now == used


@then("a new analysis uses the scans in the case now")
def uses_the_scans_now(api: TestClient, db: Database, story: Story) -> None:
    assert story.reply.status_code == 202
    earlier, new = sorted(saved_analyses(db), key=lambda analysis: analysis.started_at)
    case = open_case(api, story.case_id)
    assert (case["status"], case["analysis"]["id"]) == ("analyzing", str(new.id))
    assert used_by(db, new) == in_the_case(db)
    assert earlier.status in {"failed", "cancelled"}
    assert [job.analysis_id for job in saved_jobs(db)] == [new.id]


@then("the earlier analysis still knows which scans it used")
def attempt_stays(db: Database) -> None:
    [analysis] = saved_analyses(db)
    assert (analysis.status, analysis.outline_id, analysis.volume_ml) == ("cancelled", None, 6)
    used = used_by(db, analysis)
    assert len({fingerprint for _, fingerprint in used.values()}) == 4


@then("only the files of the scans in the case are kept")
def only_current_files(db: Database, files: FileStore) -> None:
    current = {scan_id for scan_id, _ in in_the_case(db).values()}
    assert {path.parent.name for path in saved_files(files)} == current


@then(parsers.parse("the case is still {status}"))
def status_stays(api: TestClient, story: Story, status: str) -> None:
    case = open_case(api, story.case_id)
    assert case["status"] == status
    assert case["analysis"]
    assert not case["can_change_scans"]


@then("the daily cleanup deletes nothing")
def cleanup_keeps_all(db: Database, files: FileStore) -> None:
    before = saved_files(files)
    # Two files for each of the four scans, and the outline of the cancelled analysis.
    assert len(before) == 9
    make_older(files, hours=25)
    assert clean_up(db, files) == 0
    assert saved_files(files) == before


@then("the daily cleanup deletes the outline and nothing else")
def cleanup_deletes_outline(db: Database, files: FileStore) -> None:
    assert len(list(files.root.rglob(OUTLINE))) == 1
    make_older(files, hours=25)
    assert clean_up(db, files) == 1
    only_current_files(db, files)
    assert len(saved_files(files)) == 8


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (("draft", None), (200, None)),
        (("failed", None), (200, None)),
        (("cancelled", None), (200, None)),
        (("analyzing", None), (409, "case_is_analyzing")),
        (("done", "uncertain"), (409, "case_has_result")),
        (("failed", "no_tumor_detected"), (409, "case_has_result")),
        (("cancelled", "glioblastoma"), (409, "case_has_result")),
        # Cancelling first wouldn't help, so the message doesn't suggest it.
        (("analyzing", "astrocytoma"), (409, "case_has_result")),
    ],
)
def test_the_reply_says_what_the_request_will_do(
    api: TestClient,
    db: Database,
    ready: str,
    now: tuple[str, str | None],
    expected: tuple[int, str | None],
) -> None:
    """`now` is the case's status, and the result of an earlier analysis if there was one."""
    status, earlier_result = now
    use_release(db, 1)
    start(api, ready)
    api.post(f"/api/cases/{ready}/cancel")
    with db.transaction("Not used") as session:
        [analysis] = session.scalars(select(AnalysisRecord))
        analysis.result = earlier_result
    change_case(db, ready, status=status)
    is_offered = open_case(api, ready)["can_change_scans"]

    reply = change_scans(api, ready)

    assert (reply.status_code, reply.json().get("code")) == expected
    # A draft needs no button, and pressing it in an old tab does no harm.
    assert is_offered == (expected == (200, None) and status != "draft")


def test_each_refusal_has_its_own_status_and_code(
    api: TestClient, db: Database, case_id: str
) -> None:
    def refusal(asked: str) -> tuple[int, str]:
        reply = change_scans(api, asked)
        return reply.status_code, reply.json()["code"]

    assert refusal(str(uuid4())) == (404, "case_not_found")
    change_case(db, case_id, owner_id=uuid4())
    assert refusal(case_id) == (404, "case_not_found")
    reply = change_scans(api, "not-an-id")
    assert (reply.status_code, reply.json()) == (422, INVALID)
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)
    assert refusal(case_id) == (503, "storage_unavailable")


@pytest.fixture
def cancelled(api: TestClient, db: Database, files: FileStore, ready: str) -> str:
    """Return a cancelled case with an outline."""
    use_release(db, 1)
    cancelled_with_outline(api, db, files, Story(ready))
    return ready


def test_an_unexpected_failure_changes_nothing(
    api: TestClient, files: FileStore, cancelled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("a private detail")

    before, kept = open_case(api, cancelled), saved_files(files)
    with monkeypatch.context() as broken:
        broken.setattr("brainseg.api.analyses.routes.describe_case", fail)
        reply = change_scans(api, cancelled)

    assert (reply.status_code, reply.json()) == (
        500,
        {
            "code": "unexpected_error",
            "message": "Something went wrong on our side. Please try again.",
        },
    )
    assert open_case(api, cancelled) == before
    assert saved_files(files) == kept


def test_every_earlier_outline_goes(
    api: TestClient, db: Database, files: FileStore, cancelled: str
) -> None:
    cancelled_with_outline(api, db, files, Story(cancelled))
    assert len(list(files.root.rglob(OUTLINE))) == 2

    assert change_scans(api, cancelled).status_code == 200

    assert not list(files.root.rglob(OUTLINE))
    assert [analysis.outline_id for analysis in saved_analyses(db)] == [None, None]


def test_an_earlier_outline_can_no_longer_be_opened(api: TestClient, cancelled: str) -> None:
    outline_url = open_case(api, cancelled)["analysis"]["outline_url"]
    assert api.get(outline_url).status_code == 200

    change_scans(api, cancelled)

    reply = api.get(outline_url)
    assert (reply.status_code, reply.json()["code"]) == (404, "outline_not_found")


def test_the_cleanup_deletes_a_replaced_scan_that_an_earlier_analysis_used(
    api: TestClient, db: Database, files: FileStore, cancelled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    change_scans(api, cancelled)
    with monkeypatch.context() as stuck:
        stuck.setattr(FileStore, "delete", lambda *_: False)
        add(api, cancelled, "t2", NEW_T2)
    assert len({path.parent.name for path in saved_files(files)}) == 5
    make_older(files, hours=25)

    assert clean_up(db, files) == 1

    only_current_files(db, files)


def test_a_late_worker_whose_scans_are_gone_reports_no_failure(
    api: TestClient,
    db: Database,
    files: FileStore,
    ready: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class SlowStore(FileStore):
        """A store where the scans change just as the worker starts to read them."""

        def read(self, name: str) -> bytes:
            if open_case(api, ready)["status"] == "analyzing":
                api.post(f"/api/cases/{ready}/cancel")
                change_scans(api, ready)
                add(api, ready, "t2", NEW_T2)
            return super().read(name)

    use_release(db, 1)
    start(api, ready)

    with caplog.at_level(logging.INFO):
        assert outline_worker(db, SlowStore(files.root)).do_next()

    assert "A result came too late and was not saved" in caplog.text
    assert "failed" not in caplog.text
    assert open_case(api, ready)["status"] == "draft"

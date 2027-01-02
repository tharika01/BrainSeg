from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import event, func, select, text, update

from brainseg.api.cases.service import find_case
from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database, database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisScanRecord,
    AnalysisStatus,
    JobRecord,
    StepRecord,
    StepStatus,
)
from brainseg.file_store.store import FileStore
from tests.helpers.analyzing import add_four, saved_analyses, saved_jobs, start, use_release
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case
from tests.helpers.dying_server import run_until_it_dies
from tests.helpers.uploading import (
    TYPES,
    add,
    good_scan,
    saved_scans,
    someone_waits,
    wait_until,
)
from tests.integration.api.conftest import blank_case

scenarios("start.feature")


@given(parsers.parse("release {release:d} is in use"))
@when(parsers.parse("release {release:d} comes into use"))
def release_in_use(db: Database, release: int) -> None:
    use_release(db, release)


@given("I have a case with four good scans")
def ready_case(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    add_four(api, story.case_id)


@given("I have a case with the same scan in two rows")
def same_scan_twice(api: TestClient, story: Story) -> None:
    ready_case(api, story)
    add(api, story.case_id, "t2", good_scan(0))


@given("the T2 scan was removed in another tab")
def removed_elsewhere(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}/scans/t2").status_code == 204


@given("the case was deleted in another tab")
def deleted_elsewhere(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}").status_code == 204


@when("I press Start analysis")
def press_start(api: TestClient, story: Story) -> None:
    story.replies.append(api.post(f"/api/cases/{story.case_id}/analyze"))


@when("I press Start analysis in two tabs at the same moment")
def press_in_two_tabs(api: TestClient, db: Database, story: Story) -> None:
    with ThreadPoolExecutor(2) as tabs:
        with db.transaction("Not used") as session:
            # Holding the case makes both tabs wait at the same point, then race.
            find_case(session, LOCAL_USER, UUID(story.case_id), to_change=True)
            pressed = [
                tabs.submit(api.post, f"/api/cases/{story.case_id}/analyze") for _ in range(2)
            ]
            wait_until(lambda: someone_waits(db, number=2))
        story.replies = [tab.result() for tab in pressed]


@when("I replace the T2 scan")
def replace_t2(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t2", good_scan(9)))


@when("I remove the T2 scan")
def remove_t2(api: TestClient, story: Story) -> None:
    story.replies.append(api.delete(f"/api/cases/{story.case_id}/scans/t2"))


@when(parsers.parse("I press Start analysis and the server stops {moment}"))
def server_stops(db: Database, files: FileStore, story: Story, moment: str) -> None:
    def press(client: httpx2.Client) -> None:
        with pytest.raises(httpx2.TransportError):
            client.post(f"/api/cases/{story.case_id}/analyze")

    run_until_it_dies(moment, db, files, press)


@then(parsers.parse("the analysis has started with release {release:d}"))
def has_started(story: Story, release: int) -> None:
    assert story.reply.status_code == 202
    case = story.reply.json()
    assert (case["id"], case["status"]) == (story.case_id, "analyzing")
    started = datetime.fromisoformat(case["analysis"]["started_at"])
    assert abs(datetime.now(UTC) - started) < timedelta(minutes=1)
    # Everything a later step fills in is there already, and empty.
    assert case["analysis"] == {
        "id": case["analysis"]["id"],
        "release": release,
        "is_made_up": False,
        "started_at": case["analysis"]["started_at"],
        "finished_at": None,
        "steps": case["analysis"]["steps"],
        "service_responding": True,
        "outline_url": None,
        "volume_ml": None,
        "model_answers": None,
        "result": None,
        "confidence": None,
        "explanation": None,
    }


@then("all four steps are waiting")
def all_waiting(story: Story) -> None:
    assert story.reply.json()["analysis"]["steps"] == [
        {"step": "check_scans", "status": "waiting"},
        {"step": "find_tumor", "status": "waiting"},
        {"step": "identify_type", "status": "waiting"},
        {"step": "explain", "status": "waiting"},
    ]


@then("there is one analysis, and one job in the outline queue")
def one_of_each(db: Database) -> None:
    [analysis] = saved_analyses(db)
    [job] = saved_jobs(db)
    assert (job.analysis_id, job.queue) == (analysis.id, "outline")
    assert (job.loan_number, job.loan_ends_at) == (0, None)


@then("the case shows the same analysis")
def same_analysis(story: Story) -> None:
    started, opened = story.replies
    assert opened.status_code == 200
    assert opened.json() == started.json()


@then("I get the analysis that is already running")
def already_running(api: TestClient, db: Database, story: Story) -> None:
    [analysis] = saved_analyses(db)
    assert story.reply.status_code == 200
    assert story.reply.json()["analysis"]["id"] == str(analysis.id)
    assert story.reply.json() == api.get(f"/api/cases/{story.case_id}").json()


@then("one tab starts the analysis and the other gets the same one")
def one_each(story: Story) -> None:
    assert sorted(reply.status_code for reply in story.replies) == [200, 202]
    first, second = (reply.json() for reply in story.replies)
    assert first == second


@then("the case is an untouched draft")
def untouched(api: TestClient, db: Database, story: Story) -> None:
    case = api.get(f"/api/cases/{story.case_id}").json()
    assert (case["status"], case["analysis"]) == ("draft", None)
    with db.transaction("Not used") as session:
        for record in (AnalysisRecord, AnalysisScanRecord, StepRecord, JobRecord):
            assert session.scalar(select(func.count()).select_from(record)) == 0


@then("pressing Start analysis again works")
def works_now(api: TestClient, story: Story) -> None:
    assert start(api, story.case_id) == (202, None)


@then(parsers.parse("the case still uses release {release:d}"))
def still_uses(story: Story, release: int) -> None:
    assert story.reply.json()["analysis"]["release"] == release


@then("the case keeps its four scans")
def keeps_scans(api: TestClient, story: Story) -> None:
    assert (story.reply.status_code, story.reply.json()["code"]) == (409, "not_a_draft")
    started = story.replies[0].json()
    assert api.get(f"/api/cases/{story.case_id}").json()["scans"] == started["scans"]


@pytest.fixture
def ready(api: TestClient, case_id: str) -> str:
    """Return a case that only needs a release to start."""
    add_four(api, case_id)
    return case_id


def test_each_refusal_has_its_own_status_and_code(
    api: TestClient, db: Database, case_id: str
) -> None:
    assert start(api, case_id) == (503, "analysis_not_available")
    use_release(db, 1)
    assert start(api, case_id) == (409, "scans_missing")
    add_four(api, case_id)
    add(api, case_id, "flair", good_scan(0))
    assert start(api, case_id) == (409, "scans_do_not_match")
    assert start(api, str(uuid4())) == (404, "case_not_found")
    change_case(db, case_id, owner_id=uuid4())
    assert start(api, case_id) == (404, "case_not_found")


def test_an_address_that_is_not_an_id_is_refused(api: TestClient) -> None:
    reply = api.post("/api/cases/not-an-id/analyze")
    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_without_postgres_start_says_so(api: TestClient) -> None:
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)
    assert start(api, str(uuid4())) == (503, "storage_unavailable")


def test_an_unexpected_failure_saves_nothing(
    api: TestClient, db: Database, ready: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("a private detail")

    use_release(db, 1)
    monkeypatch.setattr("brainseg.api.analyses.routes.describe_case", fail)
    assert start(api, ready) == (500, "unexpected_error")
    assert (saved_analyses(db), saved_jobs(db)) == ([], [])


def test_it_records_exactly_which_scans_it_used(api: TestClient, db: Database, ready: str) -> None:
    use_release(db, 1)
    assert start(api, ready) == (202, None)

    [analysis] = saved_analyses(db)
    with db.transaction("Not used") as session:
        used = session.scalars(select(AnalysisScanRecord)).all()

    assert {scan.analysis_id for scan in used} == {analysis.id}
    assert {scan.scan_type for scan in used} == set(TYPES)
    assert {(scan.scan_type, scan.scan_id, scan.fingerprint) for scan in used} == {
        (scan.scan_type, scan.id, scan.fingerprint) for scan in saved_scans(db)
    }


def end(db: Database, case_id: str, status: AnalysisStatus) -> None:
    """Finish the running analysis, as a worker will."""
    with db.transaction("Not used") as session:
        session.execute(text("UPDATE analyses SET status = :status"), {"status": status})
        session.execute(text("DELETE FROM jobs"))
    change_case(db, case_id, status=status)


def test_a_result_from_the_models_in_use_is_not_made_twice(
    api: TestClient, db: Database, ready: str
) -> None:
    use_release(db, 1)
    start(api, ready)
    end(db, ready, AnalysisStatus.DONE)

    reply = api.post(f"/api/cases/{ready}/analyze")

    assert (reply.status_code, reply.json()) == (
        409,
        {
            "code": "already_analyzed",
            "message": "This case already has a result from the models in use.",
        },
    )
    use_release(db, 2)
    assert start(api, ready) == (202, None)


@pytest.mark.parametrize("status", [AnalysisStatus.FAILED, AnalysisStatus.CANCELLED])
def test_the_case_shows_its_newest_analysis(
    api: TestClient, db: Database, ready: str, status: AnalysisStatus
) -> None:
    use_release(db, 1)
    start(api, ready)
    end(db, ready, status)
    first = api.get(f"/api/cases/{ready}").json()["analysis"]["id"]
    use_release(db, 2)

    newest = api.post(f"/api/cases/{ready}/analyze").json()["analysis"]

    assert (newest["release"], newest["id"] != first) == (2, True)
    assert api.get(f"/api/cases/{ready}").json()["analysis"] == newest
    change_case(db, ready, status="draft")
    assert api.get(f"/api/cases/{ready}").json()["analysis"] is None


def test_deleting_a_case_deletes_everything_about_its_analysis(
    api: TestClient, db: Database, ready: str
) -> None:
    use_release(db, 1)
    start(api, ready)
    change_case(db, ready, status="cancelled")

    assert api.delete(f"/api/cases/{ready}").status_code == 204

    with db.transaction("Not used") as session:
        for record in (AnalysisRecord, AnalysisScanRecord, StepRecord, JobRecord):
            assert session.scalar(select(func.count()).select_from(record)) == 0


def test_renaming_a_case_keeps_its_progress_on_the_page(
    api: TestClient, db: Database, ready: str
) -> None:
    use_release(db, 1)
    started = api.post(f"/api/cases/{ready}/analyze").json()

    renamed = api.patch(f"/api/cases/{ready}", json={"name": "Visit one"}).json()

    assert renamed == {**started, "name": "Visit one"}


def test_made_up_models_work_only_when_this_computer_allows_them(
    api: TestClient, db: Database, ready: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_release(db, 0)
    monkeypatch.delenv("BRAINSEG_STAND_IN", raising=False)
    assert start(api, ready) == (503, "analysis_not_available")

    monkeypatch.setenv("BRAINSEG_STAND_IN", "1")
    started = api.post(f"/api/cases/{ready}/analyze")

    assert started.status_code == 202
    assert (started.json()["analysis"]["release"], started.json()["analysis"]["is_made_up"]) == (
        0,
        True,
    )


def test_a_step_ending_while_the_case_is_read_never_mixes_two_moments(
    api: TestClient, db: Database, ready: str
) -> None:
    use_release(db, 3)
    start(api, ready)
    interrupted: list[str] = []

    def end_it_between_two_questions(*given: object) -> None:
        if "FROM analyses" in str(given[2]) and not interrupted:
            interrupted.append(ready)
            end(db, ready, AnalysisStatus.DONE)
            with db.transaction("Not used") as session:
                session.execute(update(StepRecord).values(status=StepStatus.DONE))

    event.listen(db.engine, "before_cursor_execute", end_it_between_two_questions)
    try:
        seen = api.get(f"/api/cases/{ready}").json()
    finally:
        event.remove(db.engine, "before_cursor_execute", end_it_between_two_questions)

    assert interrupted
    assert seen["status"] == "analyzing"
    assert {step["status"] for step in seen["analysis"]["steps"]} == {"waiting"}

from concurrent.futures import Future, ThreadPoolExecutor
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import delete, select

from brainseg.database.connection import Database
from brainseg.database.records import AnalysisScanRecord, ReleaseInUseRecord
from brainseg.file_store.store import FileStore
from tests.helpers.analyzing import saved_analyses, saved_jobs, start, use_release
from tests.helpers.cases import INVALID, Story, change_case
from tests.helpers.overlapping import just_before_saving
from tests.helpers.uploading import someone_waits, wait_until
from tests.helpers.working import (
    failing,
    outline_worker,
    small_tumor,
    sure,
    type_models,
    type_worker,
)
from tests.integration.api.analyses.conftest import cancel, press_start, pressed_start
from tests.integration.api.conftest import postgres_is_down

scenarios("rerun.feature")

when("I press Rerun analysis")(press_start)
given("I pressed Rerun analysis")(pressed_start)


def find(db: Database, files: FileStore, kind: str) -> None:
    """Let both workers finish the analysis that is waiting."""
    assert outline_worker(db, files, small_tumor).do_next()
    assert type_worker(db, files, type_models(sure(kind), sure(kind))).do_next()


@given(parsers.re(r"the analysis found an? (?P<kind>\w+)"))
def found(db: Database, files: FileStore, kind: str) -> None:
    find(db, files, kind)


@given("the analysis failed")
def failed(db: Database, files: FileStore) -> None:
    worker = outline_worker(db, files, failing(3))
    while worker.do_next():
        pass


@given("the analysis was cancelled")
def was_cancelled(api: TestClient, story: Story) -> None:
    cancel(api, story)
    assert story.reply.json()["status"] == "cancelled"


@given("no release is in use")
def nothing_in_use(db: Database) -> None:
    with db.transaction("Not used") as session:
        session.execute(delete(ReleaseInUseRecord))


@when("I press Rerun analysis in two tabs at the same moment")
def press_in_two_tabs(api: TestClient, db: Database, story: Story) -> None:
    address = f"/api/cases/{story.case_id}/analyze"
    second: list[Future[httpx2.Response]] = []

    with ThreadPoolExecutor(1) as other_tab:

        def press_and_see_it_wait() -> None:
            second.append(other_tab.submit(api.post, address))
            wait_until(lambda: someone_waits(db))

        # The first has saved nothing yet when the second arrives.
        with just_before_saving(db, press_and_see_it_wait) as pick_next_step:
            pick_next_step()
            first = api.post(address)
        story.replies = [first, second[0].result()]


def first_analysis(story: Story) -> str:
    return str(story.replies[0].json()["analysis"]["id"])


@when("I open the analysis by its address")
def open_first(api: TestClient, story: Story) -> None:
    address = f"/api/cases/{story.case_id}/analyses/{first_analysis(story)}"
    story.replies.append(api.get(address))


@when("I open the previous analysis")
def open_previous(api: TestClient, story: Story) -> None:
    [previous] = story.reply.json()["previous_analyses"]
    story.replies.append(api.get(f"/api/cases/{story.case_id}/analyses/{previous['id']}"))


@then("I can rerun it")
def can_rerun(story: Story) -> None:
    assert story.reply.json()["can_rerun"] is True


@then("I can't rerun it")
def cannot_rerun(story: Story) -> None:
    assert story.reply.json()["can_rerun"] is False


@then(parsers.parse("a new analysis starts with release {release:d}"))
def rerun_started(story: Story, release: int) -> None:
    assert story.reply.status_code == 202
    case = story.reply.json()
    assert (case["status"], case["analysis"]["release"]) == ("analyzing", release)
    assert case["analysis"]["id"] != first_analysis(story)
    assert {step["status"] for step in case["analysis"]["steps"]} == {"waiting"}
    assert case["analysis"]["outline_url"] is None


@then("it uses the same four scans as the first")
def same_scans(db: Database) -> None:
    with db.transaction("Not used") as session:
        used = session.scalars(select(AnalysisScanRecord)).all()
    scans_of = {
        analysis.id: {
            (scan.scan_type, scan.scan_id, scan.fingerprint)
            for scan in used
            if scan.analysis_id == analysis.id
        }
        for analysis in saved_analyses(db)
    }
    first, second = scans_of.values()
    assert len(first) == 4
    assert first == second


@then("no previous analysis is offered")
def none_offered(story: Story) -> None:
    assert story.reply.json()["previous_analyses"] == []


@then(parsers.parse("the previous analyses are {expected}"))
def previous_are(story: Story, expected: str) -> None:
    previous = story.reply.json()["previous_analyses"]
    assert all(each["id"] and each["finished_at"] for each in previous)
    said = [f"{each['result']} from release {each['release']}" for each in previous]
    assert ", ".join(said) == expected


@then(parsers.parse("the case is {status}, and so is its row in the list"))
def status_everywhere(api: TestClient, story: Story, status: str) -> None:
    [row] = api.get("/api/cases").json()["cases"]
    assert (story.reply.json()["status"], row["status"], row["result"]) == (status, status, None)


@then(parsers.parse("it has its own steps, result and outline, from release {release:d}"))
def own_everything(api: TestClient, story: Story, release: int) -> None:
    assert story.reply.status_code == 200
    previous = story.reply.json()
    assert previous["id"] == first_analysis(story)
    assert (previous["release"], previous["result"]) == (release, "glioblastoma")
    assert [step["status"] for step in previous["steps"]] == ["done"] * 4
    assert previous["id"] in previous["outline_url"]
    assert api.get(previous["outline_url"]).status_code == 200


@then("one tab starts the rerun and the other gets the same one")
def one_rerun(story: Story) -> None:
    first, second = story.replies
    assert (first.status_code, second.status_code) == (202, 200)
    assert first.json() == second.json()


@then("I get the same case back")
def same_case_back(story: Story) -> None:
    assert story.reply.status_code == 200
    assert story.reply.json() == story.replies[-2].json()


@then(parsers.re(r"there (?:is|are) (?P<number>\d+) analys[ei]s"))
def count(db: Database, number: str) -> None:
    assert len(saved_analyses(db)) == int(number)


@then("one job is waiting")
def one_job(db: Database) -> None:
    assert len(saved_jobs(db)) == 1


NOT_FOUND = {
    "code": "analysis_not_found",
    "message": "We couldn't find this analysis. Go back to the case and open it from there.",
}


@pytest.fixture
def analysis_id(api: TestClient, db: Database, ready: str) -> str:
    use_release(db, 3)
    """Return an analysis that is waiting to start."""
    return str(api.post(f"/api/cases/{ready}/analyze").json()["analysis"]["id"])


def test_an_analysis_looks_the_same_by_itself_as_in_its_case(
    api: TestClient, ready: str, analysis_id: str
) -> None:
    alone = api.get(f"/api/cases/{ready}/analyses/{analysis_id}")

    assert alone.status_code == 200
    assert alone.json() == api.get(f"/api/cases/{ready}").json()["analysis"]


def test_an_analysis_that_does_not_exist_is_not_found(api: TestClient, ready: str) -> None:
    reply = api.get(f"/api/cases/{ready}/analyses/{uuid4()}")
    assert (reply.status_code, reply.json()) == (404, NOT_FOUND)


def test_an_analysis_opens_only_through_its_own_case(
    api: TestClient, ready: str, analysis_id: str
) -> None:
    other_case = api.post("/api/cases").json()["id"]
    assert other_case != ready

    reply = api.get(f"/api/cases/{other_case}/analyses/{analysis_id}")

    assert (reply.status_code, reply.json()) == (404, NOT_FOUND)


def test_nobody_can_open_another_persons_analysis(
    api: TestClient, db: Database, ready: str, analysis_id: str
) -> None:
    change_case(db, ready, owner_id=uuid4())
    reply = api.get(f"/api/cases/{ready}/analyses/{analysis_id}")
    assert (reply.status_code, reply.json()["code"]) == (404, "case_not_found")


def test_an_address_that_is_not_an_id_is_refused(api: TestClient, ready: str) -> None:
    reply = api.get(f"/api/cases/{ready}/analyses/not-an-id")
    assert (reply.status_code, reply.json()) == (422, INVALID)


def test_without_postgres_an_analysis_can_be_tried_again(
    api: TestClient, ready: str, analysis_id: str
) -> None:
    postgres_is_down(api)
    reply = api.get(f"/api/cases/{ready}/analyses/{analysis_id}")
    assert (reply.status_code, reply.json()) == (
        503,
        {
            "code": "storage_unavailable",
            "message": "We couldn't open this analysis. Please try again.",
        },
    )


@pytest.fixture
def finished(db: Database, files: FileStore, ready: str, analysis_id: str) -> str:
    """Return a case with a result from release 3."""
    del analysis_id  # Named so that there is an analysis to finish
    find(db, files, "glioblastoma")
    return ready


def test_a_draft_offers_neither_a_rerun_nor_a_previous_analysis(
    api: TestClient, db: Database, finished: str
) -> None:
    use_release(db, 4)
    change_case(db, finished, status="draft")

    case = api.get(f"/api/cases/{finished}").json()

    assert (case["can_rerun"], case["previous_analyses"]) == (False, [])


@pytest.mark.parametrize("release", [None, 3, 4])
@pytest.mark.parametrize("ended", ["done", "failed", "cancelled"])
def test_what_the_page_offers_is_what_start_allows(
    api: TestClient, db: Database, finished: str, ended: str, release: int | None
) -> None:
    change_case(db, finished, status=ended)
    if release is None:
        nothing_in_use(db)
    else:
        use_release(db, release)

    offered = api.get(f"/api/cases/{finished}").json()["can_rerun"]

    assert offered == (start(api, finished)[0] == 202)

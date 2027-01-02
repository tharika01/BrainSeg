from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import scenarios, then, when
from sqlalchemy import func, select

from brainseg.api.cases.service import find_case
from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database, database
from brainseg.database.records import CaseRecord
from brainseg.file_store.places import OUTLINE, outline_folder
from brainseg.file_store.store import FileStore
from tests.helpers.analyzing import saved_analyses, saved_jobs, start, use_release
from tests.helpers.cases import INVALID, NOBODY_LISTENS_HERE, Story, change_case
from tests.helpers.overlapping import just_before_saving
from tests.helpers.uploading import saved_files, someone_waits, wait_until
from tests.helpers.working import doing_first, failing, outline_worker
from tests.integration.api.analyses.conftest import Model, cancel, delete_it

scenarios("cancel.feature")

Cancelling = Callable[[], Future[httpx2.Response]]


@pytest.fixture
def other_tab(api: TestClient, story: Story) -> Iterator[Cancelling]:
    """Return a way to cancel without waiting for the reply."""
    with ThreadPoolExecutor(1) as tab:
        yield lambda: tab.submit(api.post, f"/api/cases/{story.case_id}/cancel")


@when("the outline worker does its next job and I cancel meanwhile")
def cancel_meanwhile(
    api: TestClient, db: Database, files: FileStore, story: Story, model: Model
) -> None:
    act = doing_first(lambda: cancel(api, story), model.find_tumor)
    assert outline_worker(db, files, act).do_next()
    assert story.reply.json()["status"] == "cancelled", "It has to take effect at once"


@when("the outline worker does its next job and I cancel and delete meanwhile")
def cancel_and_delete_meanwhile(
    api: TestClient, db: Database, files: FileStore, story: Story, model: Model
) -> None:
    def act() -> None:
        cancel(api, story)
        delete_it(api, story)

    assert outline_worker(db, files, doing_first(act, model.find_tumor)).do_next()


@when("I cancel while the worker is saving")
def worker_is_first(
    db: Database, files: FileStore, story: Story, model: Model, other_tab: Cancelling
) -> None:
    pressed: list[Future[httpx2.Response]] = []

    def cancel_and_see_it_wait() -> None:
        pressed.append(other_tab())
        wait_until(lambda: someone_waits(db))

    with just_before_saving(db, cancel_and_see_it_wait) as pick_next_step:
        # Once the model has run, the next step saves what it found.
        assert outline_worker(db, files, doing_first(pick_next_step, model.find_tumor)).do_next()
    story.replies.append(pressed[0].result())


@when("the worker wants to save while I am cancelling")
def cancel_is_first(
    db: Database, files: FileStore, story: Story, model: Model, other_tab: Cancelling
) -> None:
    pressed: list[Future[httpx2.Response]] = []
    has_cancelled = Event()

    def see_the_worker_wait() -> None:
        has_cancelled.set()
        wait_until(lambda: someone_waits(db))

    with just_before_saving(db, see_the_worker_wait) as pick_next_step:

        def cancel_but_do_not_save_yet() -> None:
            pick_next_step()
            pressed.append(other_tab())
            assert has_cancelled.wait(10)

        act = doing_first(cancel_but_do_not_save_yet, model.find_tumor)
        assert outline_worker(db, files, act).do_next()
        story.replies.append(pressed[0].result())


@when("I cancel in two tabs at the same moment")
def cancel_in_two_tabs(api: TestClient, db: Database, story: Story) -> None:
    with ThreadPoolExecutor(2) as tabs:
        with db.transaction("Not used") as session:
            # Holding the case makes both tabs wait at the same point, then race.
            find_case(session, LOCAL_USER, UUID(story.case_id), to_change=True)
            pressed = [
                tabs.submit(api.post, f"/api/cases/{story.case_id}/cancel") for _ in range(2)
            ]
            wait_until(lambda: someone_waits(db, number=2))
        story.replies = [tab.result() for tab in pressed]


@then("the case is cancelled")
def is_cancelled(api: TestClient, story: Story) -> None:
    assert story.reply.status_code == 200
    case = story.reply.json()
    assert case["status"] == "cancelled"
    assert case["analysis"]["finished_at"]
    assert (case["analysis"]["result"], case["analysis"]["explanation"]) == (None, None)
    assert api.get(f"/api/cases/{story.case_id}").json() == case


@then("the outline worker has nothing to do")
def nothing_to_do(db: Database, files: FileStore) -> None:
    assert not outline_worker(db, files).do_next()


@then("the outline and its size are kept")
def outline_kept(db: Database, files: FileStore, story: Story) -> None:
    [analysis] = saved_analyses(db)
    assert analysis.outline_id
    folder = outline_folder(UUID(story.case_id), analysis.outline_id)
    assert list(files.root.rglob(OUTLINE)) == [files.saved / folder / OUTLINE]
    assert story.reply.json()["analysis"]["volume_ml"] == 6


@then("both replies are the same")
def same_replies(story: Story) -> None:
    first, second = story.replies[-2:]
    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json()


@then("no record and no file of it is left")
def no_trace(db: Database, files: FileStore) -> None:
    with db.transaction("Not used") as session:
        assert session.scalar(select(func.count()).select_from(CaseRecord)) == 0
    assert (saved_analyses(db), saved_jobs(db), saved_files(files)) == ([], [], [])


def refusal(api: TestClient, case_id: str) -> tuple[int, str]:
    reply = api.post(f"/api/cases/{case_id}/cancel")
    return reply.status_code, reply.json()["code"]


def test_each_refusal_has_its_own_status_and_code(
    api: TestClient, db: Database, case_id: str
) -> None:
    assert refusal(api, case_id) == (409, "not_analyzing")
    assert refusal(api, str(uuid4())) == (404, "case_not_found")
    change_case(db, case_id, owner_id=uuid4())
    assert refusal(api, case_id) == (404, "case_not_found")
    reply = api.post("/api/cases/not-an-id/cancel")
    assert (reply.status_code, reply.json()) == (422, INVALID)
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)
    assert refusal(api, case_id) == (503, "storage_unavailable")


def test_an_unexpected_failure_cancels_nothing(
    api: TestClient, db: Database, ready: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("a private detail")

    use_release(db, 1)
    start(api, ready)
    before = api.get(f"/api/cases/{ready}").json()
    with monkeypatch.context() as broken:
        broken.setattr("brainseg.api.analyses.routes.describe_case", fail)
        reply = api.post(f"/api/cases/{ready}/cancel")

    assert (reply.status_code, reply.json()) == (
        500,
        {
            "code": "unexpected_error",
            "message": "Something went wrong on our side. Please try again.",
        },
    )
    assert api.get(f"/api/cases/{ready}").json() == before
    assert len(saved_jobs(db)) == 1


def test_an_analysis_that_failed_first_stays_failed(
    api: TestClient, db: Database, files: FileStore, ready: str
) -> None:
    use_release(db, 1)
    start(api, ready)
    worker = outline_worker(db, files, failing(3))
    while worker.do_next():
        pass
    failed = api.get(f"/api/cases/{ready}").json()
    assert failed["status"] == "failed"

    reply = api.post(f"/api/cases/{ready}/cancel")

    assert (reply.status_code, reply.json()) == (200, failed)


def test_a_draft_with_earlier_analyses_has_nothing_to_cancel(
    api: TestClient, db: Database, ready: str
) -> None:
    use_release(db, 1)
    start(api, ready)
    api.post(f"/api/cases/{ready}/cancel")
    change_case(db, ready, status="draft")

    assert refusal(api, ready) == (409, "not_analyzing")

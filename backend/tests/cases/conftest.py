"""The words every scenario about cases can use."""

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from threading import Thread
from uuid import UUID, uuid4

import httpx2
import pytest
import uvicorn
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when
from sqlalchemy import func, select, update

from brainseg.api.main import app
from brainseg.api.owner import LOCAL_USER
from brainseg.database.connection import Database, database
from brainseg.database.records import CaseRecord
from brainseg.file_store.store import FileStore
from tests.cases.uploading import add, good_scan, saved_files, saved_scans

NOBODY_LISTENS_HERE = "postgresql+psycopg://brainseg:brainseg@127.0.0.1:1/brainseg"


@dataclass
class Story:
    """What has happened so far in one scenario."""

    case_id: str = ""
    replies: list[httpx2.Response] = field(default_factory=list)

    @property
    def reply(self) -> httpx2.Response:
        """The latest reply."""
        return self.replies[-1]


def change_case(db: Database, case_id: str, **values: object) -> None:
    """Change a saved case directly, for states the API can't reach yet."""
    with db.transaction("The test database can't be used") as session:
        session.execute(update(CaseRecord).where(CaseRecord.id == case_id).values(values))


def save_cases(db: Database, number: int, owner: UUID = LOCAL_USER) -> list[str]:
    """Save used cases, each a minute newer than the last, and return their IDs."""
    cases = [CaseRecord.blank(owner) for _ in range(number)]
    for minute, case in enumerate(cases):
        case.is_blank = False
        case.created_at = datetime(2027, 1, 1, tzinfo=UTC) + timedelta(minutes=minute)
    with db.transaction("The test database can't be used") as session:
        session.add_all(cases)
    return [str(case.id) for case in cases]


def count_cases(db: Database) -> int:
    with db.transaction("The test database can't be used") as session:
        return session.scalar(select(func.count()).select_from(CaseRecord)) or 0


@pytest.fixture
def story() -> Story:
    return Story()


@given("I have a blank case")
@given("I pressed New case but the reply never arrived")
def blank_case(api: TestClient, story: Story) -> None:
    story.case_id = api.post("/api/cases").json()["id"]


@given("I have a case I have already used")
def used_case(api: TestClient, db: Database, story: Story) -> None:
    blank_case(api, story)
    change_case(db, story.case_id, is_blank=False)


@given("Postgres is down")
def postgres_is_down(api: TestClient) -> None:
    del api  # Named so that the real database is set first, and this replaces it
    app.dependency_overrides[database] = lambda: Database(NOBODY_LISTENS_HERE)


@when("I press New case")
@when("I try again")
def press_new_case(api: TestClient, story: Story) -> None:
    story.replies.append(api.post("/api/cases"))


@when("I open it again later")
def open_it(api: TestClient, story: Story) -> None:
    story.replies.append(api.get(f"/api/cases/{story.case_id}"))


@when("I open a case that no longer exists")
def open_missing_case(api: TestClient, story: Story) -> None:
    story.replies.append(api.get(f"/api/cases/{uuid4()}"))


@then("a new case is made")
def new_case_made(story: Story) -> None:
    assert story.reply.status_code == 201
    assert story.reply.json()["id"] != story.case_id


@then("the same case opens")
@then("the case from the first try opens")
def same_case(story: Story) -> None:
    assert story.reply.status_code == 200
    assert story.reply.json()["id"] == story.case_id


@then(parsers.re(r"I have (?P<number>\d+) cases?"))
def have_cases(db: Database, number: str) -> None:
    assert count_cases(db) == int(number)


@then(parsers.parse('I am told "{message}"'))
def told(story: Story, message: str) -> None:
    assert story.reply.status_code >= 400
    assert story.reply.json()["message"] == message


@when("I add a T1 scan")
def add_t1(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t1", good_scan()))


@then("the case has no scans and no files")
def nothing_saved(db: Database, files: FileStore) -> None:
    assert saved_scans(db) == []
    no_files_left(files)


@then("no files are left")
def no_files_left(files: FileStore) -> None:
    assert saved_files(files) == []


@pytest.fixture
def case_id(api: TestClient) -> str:
    return str(api.post("/api/cases").json()["id"])


@pytest.fixture
def real_server(api: TestClient) -> Iterator[httpx2.Client]:
    """Run the API as it really runs, where every request shares one main loop."""
    del api  # Named so that the test database and file store are in place
    # Without lifespan="off" its daily cleanup would run on this computer's own files.
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error", lifespan="off"))
    running = Thread(target=server.run)
    running.start()
    while not server.started:
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=20) as client:
        yield client
    server.should_exit = True
    running.join()


@given("I have a case with a T1 scan")
def case_with_scan(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    story.replies.append(add(api, story.case_id, "t1", good_scan()))


@then("the earlier scan and its files are still there")
def earlier_scan_stays(db: Database, files: FileStore, story: Story) -> None:
    earlier = story.replies[0].json()["id"]
    assert [str(scan.id) for scan in saved_scans(db)] == [earlier]
    assert [path.parent.name for path in saved_files(files)] == [earlier] * 2


@given(parsers.parse("the case became {status} in another tab"))
def case_became(db: Database, story: Story, status: str) -> None:
    change_case(db, story.case_id, status=status)


@given("the disk is full")
def disk_is_full(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(FileStore, "save", refuse)

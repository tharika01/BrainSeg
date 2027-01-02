import logging
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

import httpx2
import nibabel as nib
import numpy as np
import pytest
import uvicorn
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select, text

from brainseg.cases import uploads
from brainseg.cases.records import ScanRecord
from brainseg.database import Database
from brainseg.file_store import FileStore
from brainseg.main import app
from brainseg.scans.intake import CleanScan, take_in
from brainseg.scans.nifti import load_image
from tests.cases.conftest import Story, change_case
from tests.scans.made_up import SPOILED, ball, packed, scan_bytes, scan_naming

scenarios("add_scan.feature")

TYPES = ("t1", "t1_contrast", "t2", "flair")


def good_scan(seed: int = 0) -> bytes:
    return packed(scan_bytes(ball(seed)))


def add(
    api: TestClient | httpx2.Client, case_id: str, scan_type: str, content: bytes
) -> httpx2.Response:
    return api.put(f"/api/cases/{case_id}/scans/{scan_type}", content=content)


def add_together(api: TestClient, case_id: str, chosen: dict[str, bytes]) -> list[httpx2.Response]:
    with ThreadPoolExecutor(len(chosen)) as rows:
        return list(rows.map(lambda row: add(api, case_id, *row), chosen.items()))


def saved_files(files: FileStore) -> list[Path]:
    """Return every file in the store, finished or not."""
    return sorted(path for path in files.root.rglob("*") if path.is_file())


def saved_scans(db: Database) -> list[ScanRecord]:
    with db.transaction("Not used") as session:
        return list(session.scalars(select(ScanRecord)))


@given("the disk is full")
def disk_is_full(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(FileStore, "save", refuse)


@when("I add a T1 scan")
def add_t1(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t1", good_scan()))


@when("I add a file that isn't a scan")
def add_something_else(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, story.case_id, "t1", b"just some text"))


@when("I add a T1 scan to a case that no longer exists")
def add_to_missing_case(api: TestClient, story: Story) -> None:
    story.replies.append(add(api, str(uuid4()), "t1", good_scan()))


@when("I add all four scans at the same time")
def add_all_four(api: TestClient, story: Story) -> None:
    chosen = {scan_type: good_scan(seed) for seed, scan_type in enumerate(TYPES)}
    story.replies += add_together(api, story.case_id, chosen)
    assert [reply.status_code for reply in story.replies] == [200] * 4


@when("I add three good scans and a damaged one at the same time")
def add_three_and_a_bad_one(api: TestClient, story: Story) -> None:
    chosen = {scan_type: good_scan(seed) for seed, scan_type in enumerate(TYPES)}
    chosen["t2"] = chosen["t2"][:-20]
    story.replies += add_together(api, story.case_id, chosen)
    assert [reply.status_code for reply in story.replies] == [200, 200, 422, 200]


@when(parsers.parse("the case becomes {status} while I add a T1 scan"))
def case_changes_during_upload(api: TestClient, db: Database, story: Story, status: str) -> None:
    def pieces() -> Iterator[bytes]:
        scan = good_scan()
        yield scan[:1000]
        change_case(db, story.case_id, status=status)
        yield scan[1000:]

    address = f"/api/cases/{story.case_id}/scans/t1"
    story.replies.append(api.put(address, content=pieces()))
    assert story.reply.status_code == 409
    assert story.reply.json()["code"] == "not_a_draft"


@then("the T1 row shows our file name and a picture")
def row_shows_scan(api: TestClient, story: Story) -> None:
    scan = story.reply.json()
    short_id = story.case_id[:6]
    assert (story.reply.status_code, scan["scan_type"]) == (200, "t1")
    assert scan["file_name"] == f"case-{short_id}_t1.nii.gz"
    assert scan["is_sample"] is False
    assert scan["added_at"].endswith("Z")
    assert scan["preview_url"] == (f"/api/cases/{story.case_id}/scans/t1/preview?v={scan['id']}")
    assert api.get(f"/api/cases/{story.case_id}").json()["scans"] == [scan]
    picture = api.get(scan["preview_url"])
    assert picture.headers["content-type"] == "image/png"
    assert picture.headers["cache-control"] == "no-store"
    assert picture.content.startswith(b"\x89PNG")


def missing(api: TestClient, story: Story) -> list[str]:
    found: list[str] = api.get(f"/api/cases/{story.case_id}").json()["missing_scans"]
    return found


@then("T1 with contrast, T2 and FLAIR are still missing")
def three_missing(api: TestClient, story: Story) -> None:
    assert missing(api, story) == ["t1_contrast", "t2", "flair"]


@then("no scan is missing")
def none_missing(api: TestClient, story: Story) -> None:
    assert missing(api, story) == []
    scans = api.get(f"/api/cases/{story.case_id}").json()["scans"]
    assert [scan["scan_type"] for scan in scans] == list(TYPES)


@then("only the damaged one is missing")
def damaged_missing(api: TestClient, story: Story) -> None:
    assert missing(api, story) == ["t2"]


@then("the list shows 4 scans and the picture of the T1 scan")
def list_shows_scans(api: TestClient, story: Story) -> None:
    row = api.get("/api/cases").json()["cases"][0]
    assert row["scan_count"] == 4
    assert row["preview_url"] == story.replies[0].json()["preview_url"]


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


@pytest.mark.parametrize("code", SPOILED)
def test_each_refusal_leaves_the_earlier_scan_alone(
    api: TestClient, files: FileStore, case_id: str, code: str
) -> None:
    earlier = add(api, case_id, "t1", good_scan()).json()
    before = {path: path.read_bytes() for path in saved_files(files)}
    spoil = next(iter(SPOILED[code].values()))

    reply = add(api, case_id, "t1", spoil())

    assert (reply.status_code, reply.json()["code"]) == (422, code)
    assert reply.json()["message"]
    assert api.get(f"/api/cases/{case_id}").json()["scans"] == [earlier]
    assert {path: path.read_bytes() for path in saved_files(files)} == before


@pytest.mark.parametrize(
    "make", [lambda: bytes(50_000_001), lambda: packed(scan_bytes() + bytes(600_000_000))]
)
def test_a_file_over_either_limit_is_stopped(
    api: TestClient, files: FileStore, case_id: str, make: Callable[[], bytes]
) -> None:
    reply = add(api, case_id, "t1", make())

    assert (reply.status_code, reply.json()) == (
        413,
        {
            "code": "too_large",
            "message": "This file is too large. The limit is 50 MB, or 500 MB unpacked.",
        },
    )
    assert saved_files(files) == []


def test_the_saved_copy_has_the_same_numbers_and_position(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    add(api, case_id, "t1", good_scan())

    (saved,) = saved_scans(db)
    copy = load_image(files.saved / f"cases/{case_id}/{saved.id}/case-{case_id[:6]}_t1.nii.gz")
    original = nib.Nifti1Image.from_bytes(scan_bytes())
    assert np.array_equal(np.asarray(copy.dataobj), np.asarray(original.dataobj))
    assert np.array_equal(copy.affine, original.affine)
    assert np.array_equal(np.reshape(saved.position, (3, 4)), original.affine[:3])


def test_a_name_in_the_file_is_kept_nowhere(
    api: TestClient,
    db: Database,
    files: FileStore,
    case_id: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        reply = add(api, case_id, "t1", scan_naming("Jane Q Patient"))

    assert reply.status_code == 200
    with db.transaction("Not used") as session:
        rows = session.execute(text("SELECT cases::text || scans::text FROM cases, scans")).all()
    kept = [reply.text, caplog.text, str(rows), *map(str, saved_files(files))]
    assert not any("Jane" in words for words in kept)
    assert not any(b"Jane" in path.read_bytes() for path in saved_files(files))


def test_two_uploads_to_one_slot_leave_one_scan_and_its_files(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    with ThreadPoolExecutor(2) as tabs:
        replies = list(tabs.map(lambda seed: add(api, case_id, "t1", good_scan(seed)), (1, 2)))

    assert [reply.status_code for reply in replies] == [200, 200]
    (kept,) = saved_scans(db)
    assert {path.parent.name for path in saved_files(files)} == {str(kept.id)}
    assert len(saved_files(files)) == 2


@pytest.fixture
def real_server(api: TestClient) -> Iterator[httpx2.Client]:
    """Run the API as it really runs, where every request shares one main loop."""
    del api  # Named so that the test database and file store are in place
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    running = Thread(target=server.run)
    running.start()
    while not server.started:
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=20) as client:
        yield client
    server.should_exit = True
    running.join()


def test_other_requests_are_answered_while_four_scans_are_checked(
    real_server: httpx2.Client, case_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    others_answered = Event()
    checking = Event()

    def check_until_others_are_answered(chosen: Path, clean: Path) -> CleanScan:
        checking.set()
        assert others_answered.wait(timeout=10)
        return take_in(chosen, clean)

    monkeypatch.setattr(uploads, "take_in", check_until_others_are_answered)
    with ThreadPoolExecutor(4) as rows:
        uploading = [
            rows.submit(add, real_server, case_id, kind, good_scan(seed))
            for seed, kind in enumerate(TYPES)
        ]
        assert checking.wait(timeout=10)
        # In the main loop, the checks above would keep this from ever being answered.
        assert real_server.get(f"/api/cases/{case_id}").status_code == 200
        others_answered.set()

        assert [upload.result().status_code for upload in uploading] == [200] * 4


def test_a_slot_that_does_not_exist_is_refused(api: TestClient, case_id: str) -> None:
    reply = add(api, case_id, "ct", good_scan())

    assert (reply.status_code, reply.json()["code"]) == (422, "invalid_request")


def test_an_empty_slot_has_no_picture(api: TestClient, case_id: str) -> None:
    reply = api.get(f"/api/cases/{case_id}/scans/t1/preview")

    assert (reply.status_code, reply.json()["code"]) == (404, "preview_not_found")


def test_a_picture_whose_file_is_gone_is_not_an_error_page(
    api: TestClient, files: FileStore, case_id: str
) -> None:
    scan = add(api, case_id, "t1", good_scan()).json()
    files.delete(f"cases/{case_id}/{scan['id']}")

    reply = api.get(scan["preview_url"])

    assert (reply.status_code, reply.json()["code"]) == (404, "preview_not_found")


def test_someone_elses_case_takes_no_scans_and_shows_no_pictures(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    add(api, case_id, "t1", good_scan())
    before = saved_files(files)
    change_case(db, case_id, owner_id=uuid4())

    replies = (
        add(api, case_id, "t2", good_scan(1)),
        api.get(f"/api/cases/{case_id}/scans/t1/preview"),
    )

    assert [(reply.status_code, reply.json()["code"]) for reply in replies] == [
        (404, "case_not_found")
    ] * 2
    assert saved_files(files) == before

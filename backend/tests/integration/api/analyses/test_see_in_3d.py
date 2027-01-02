import gzip
from uuid import uuid4

import httpx2
import nibabel as nib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, scenarios, then, when

from brainseg.database.connection import Database
from brainseg.file_store.store import FileStore
from tests.helpers.analyzing import start, use_release
from tests.helpers.cases import Story, change_case
from tests.helpers.made_up_scans import BRIGHTEST, LEFT_MARK, marked_on_the_left, packed, scan_bytes
from tests.helpers.uploading import TYPES, add
from tests.helpers.working import brightest_points, no_tumor, outline_worker
from tests.integration.api.analyses.conftest import press_start
from tests.integration.api.conftest import blank_case, postgres_is_down

scenarios("see_in_3d.feature")


@given("I have a case whose scans have a mark on the patient's left")
def marked_case(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    for seed, scan_type in enumerate(TYPES):
        scan = packed(scan_bytes(marked_on_the_left(seed)), name="Jane Q Patient.nii")
        assert add(api, story.case_id, scan_type, scan).status_code == 200


@given("I pressed Start analysis")
def pressed_start(api: TestClient, story: Story) -> None:
    press_start(api, story)
    assert story.reply.status_code == 202


@when("the outline worker outlines the mark")
def outline_mark(db: Database, files: FileStore) -> None:
    assert outline_worker(db, files, brightest_points).do_next()


@when("the outline worker finds nothing to outline")
def outline_nothing(db: Database, files: FileStore) -> None:
    assert outline_worker(db, files, no_tumor).do_next()


@when("the case became cancelled in another tab")
def cancelled(db: Database, story: Story) -> None:
    change_case(db, story.case_id, status="cancelled")


@when("I ask for the outline")
def ask_for_outline(api: TestClient, story: Story) -> None:
    analysis_id = story.reply.json()["analysis"]["id"]
    story.replies.append(api.get(outline_address(story.case_id, analysis_id)))


def outline_address(case_id: str, analysis_id: object) -> str:
    return f"/api/cases/{case_id}/analyses/{analysis_id}/outline"


def check_download(reply: httpx2.Response, name: str) -> nib.Nifti1Image:
    """Check how a file was sent, and open it."""
    assert reply.status_code == 200
    assert reply.headers["content-type"] == "application/gzip"
    assert reply.headers["cache-control"] == "no-store"
    assert reply.headers["content-disposition"] == f'attachment; filename="{name}"'
    # With this header the browser would unpack the file before our code sees it.
    assert "content-encoding" not in reply.headers
    assert b"Jane" not in reply.content
    return nib.Nifti1Image.from_bytes(gzip.decompress(reply.content))


@then("each of the four scans can be downloaded")
def download_scans(api: TestClient, story: Story) -> None:
    case = story.reply.json()
    short_name = f"case-{story.case_id[:6]}"
    assert [scan["scan_type"] for scan in case["scans"]] == list(TYPES)
    for seed, scan in enumerate(case["scans"]):
        kind = scan["scan_type"]
        assert scan["file_url"] == f"/api/cases/{story.case_id}/scans/{kind}?v={scan['id']}"
        image = check_download(api.get(scan["file_url"]), f"{short_name}_{kind}.nii.gz")
        assert np.array_equal(np.asarray(image.dataobj), marked_on_the_left(seed))


@then("there is no outline to show yet")
def no_outline(story: Story) -> None:
    assert story.reply.json()["analysis"]["outline_url"] is None


def download_outline(api: TestClient, story: Story) -> nib.Nifti1Image:
    analysis = story.reply.json()["analysis"]
    assert analysis["outline_url"] == outline_address(story.case_id, analysis["id"])
    return check_download(
        api.get(analysis["outline_url"]), f"case-{story.case_id[:6]}_outline.nii.gz"
    )


@then("the outline can be downloaded")
def outline_downloads(api: TestClient, story: Story) -> None:
    download_outline(api, story)


def middle_in_head(image: nib.Nifti1Image, *, above: float) -> list[float]:
    """Return the middle of the brightest points, in millimetres toward right, front and top."""
    points = np.argwhere(np.asarray(image.dataobj) > above)
    return [float(mm) for mm in nib.affines.apply_affine(image.affine, points.mean(axis=0))]


@then("the outline lies exactly on the mark, on the patient's left")
def on_the_mark(api: TestClient, story: Story) -> None:
    outline = download_outline(api, story)
    expected = np.zeros(outline.shape, dtype=np.uint8)
    expected[LEFT_MARK] = 1
    assert np.array_equal(np.asarray(outline.dataobj), expected)

    file_url = story.reply.json()["scans"][1]["file_url"]
    scan = nib.Nifti1Image.from_bytes(gzip.decompress(api.get(file_url).content))
    where = middle_in_head(outline, above=0)
    assert where == middle_in_head(scan, above=BRIGHTEST - 1)
    # The head's middle is at -119.5. A smaller number is further to the patient's left.
    assert where[0] == -159.5


@pytest.fixture
def analysis_id(api: TestClient, db: Database, files: FileStore, ready: str) -> str:
    """Return an analysis that has its outline."""
    use_release(db, 3)
    assert start(api, ready) == (202, None)
    assert outline_worker(db, files).do_next()
    return str(api.get(f"/api/cases/{ready}").json()["analysis"]["id"])


def refusal(reply: httpx2.Response) -> tuple[int, str, str]:
    body = reply.json()
    return reply.status_code, body["code"], body["message"]


NO_SCAN = (404, "scan_not_found", "There is no scan here. It may have been removed.")
NO_ANALYSIS = (
    404,
    "analysis_not_found",
    "We couldn't find this analysis. Go back to the case and open it from there.",
)
NO_OUTLINE = (404, "outline_not_found", "There is no outline for this analysis.")
NO_CASE = (404, "case_not_found", "We couldn't find this case. It may have been deleted.")


def test_an_empty_row_has_no_scan(api: TestClient, case_id: str) -> None:
    assert refusal(api.get(f"/api/cases/{case_id}/scans/t1")) == NO_SCAN


def test_files_that_are_gone_are_not_an_unexpected_error(
    api: TestClient, files: FileStore, ready: str, analysis_id: str
) -> None:
    for file in files.saved.rglob("*.nii.gz"):
        file.unlink()

    assert refusal(api.get(f"/api/cases/{ready}/scans/t1")) == NO_SCAN
    assert refusal(api.get(outline_address(ready, analysis_id))) == NO_OUTLINE


def test_an_analysis_that_does_not_exist_has_its_own_error(api: TestClient, case_id: str) -> None:
    assert refusal(api.get(outline_address(case_id, uuid4()))) == NO_ANALYSIS


def test_an_outline_opens_only_through_its_own_case(
    api: TestClient, ready: str, analysis_id: str
) -> None:
    other_case = api.post("/api/cases").json()["id"]
    assert other_case != ready

    assert refusal(api.get(outline_address(other_case, analysis_id))) == NO_ANALYSIS


def test_nobody_can_open_another_persons_scan_or_outline(
    api: TestClient, db: Database, ready: str, analysis_id: str
) -> None:
    change_case(db, ready, owner_id=uuid4())

    assert refusal(api.get(f"/api/cases/{ready}/scans/t1")) == NO_CASE
    assert refusal(api.get(outline_address(ready, analysis_id))) == NO_CASE


UNREADABLE = (
    "We couldn't open this scan. Please try again.",
    "We couldn't open this outline. Please try again.",
)


def unavailable(api: TestClient, case_id: str, analysis_id: str) -> None:
    replies = (
        api.get(f"/api/cases/{case_id}/scans/t1"),
        api.get(outline_address(case_id, analysis_id)),
    )
    assert [refusal(reply) for reply in replies] == [
        (503, "storage_unavailable", message) for message in UNREADABLE
    ]


def test_a_disk_that_cannot_be_read_can_be_tried_again(
    api: TestClient, ready: str, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> bytes:
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(FileStore, "read", fail)
    unavailable(api, ready, analysis_id)


def test_without_postgres_both_can_be_tried_again(
    api: TestClient, ready: str, analysis_id: str
) -> None:
    postgres_is_down(api)
    unavailable(api, ready, analysis_id)

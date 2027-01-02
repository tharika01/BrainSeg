"""Fill a case with the sample patient. These tests use made-up scans in its place."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy.exc import OperationalError

from brainseg.api.scans import sample as samples
from brainseg.api.scans.checks import CheckedScan
from brainseg.api.scans.sample import SamplePatient
from brainseg.database.connection import Database
from brainseg.database.records import ScanType
from brainseg.file_store.store import FileStore
from brainseg.scan_files.intake import take_in
from tests.helpers.cases import Story, change_case
from tests.helpers.made_up_scans import scan_naming
from tests.helpers.uploading import TYPES, add, good_scan, saved_files, saved_scans
from tests.integration.api.conftest import blank_case

scenarios("sample_patient.feature")


def use_sample(api: TestClient, story: Story) -> None:
    story.replies.append(api.post(f"/api/cases/{story.case_id}/sample-scans"))


# The names the dataset gives them, so mixing up two rows would fail here.
FILES = {
    "UCSF-PDGM-0103_T1.nii.gz": "t1",
    "UCSF-PDGM-0103_T1c.nii.gz": "t1_contrast",
    "UCSF-PDGM-0103_T2.nii.gz": "t2",
    "UCSF-PDGM-0103_FLAIR.nii.gz": "flair",
}


@given("this computer has the sample's scans")
def has_sample(sample: SamplePatient) -> None:
    folder = next(iter(sample.files.values())).parent
    folder.mkdir(exist_ok=True)
    for seed, name in enumerate(FILES):
        (folder / name).write_bytes(good_scan(seed))


@given("one of them is damaged")
def damage_one(sample: SamplePatient) -> None:
    file = list(sample.files.values())[2]
    file.write_bytes(file.read_bytes()[:-20])


@given("I have a case filled with the sample patient")
def filled_case(api: TestClient, story: Story) -> None:
    blank_case(api, story)
    use_sample(api, story)
    assert story.reply.status_code == 200


@when("I press Use the sample patient")
def press_use_sample(api: TestClient, story: Story) -> None:
    use_sample(api, story)


def meanwhile(monkeypatch: pytest.MonkeyPatch, happens: Callable[[], object]) -> None:
    """Make something happen in another tab while the sample's scans are being checked."""
    check_all = samples.check_all

    def check_slowly(sample: SamplePatient, case_id: UUID, workspace: Path) -> list[CheckedScan]:
        checked = check_all(sample, case_id, workspace)
        happens()
        return checked

    monkeypatch.setattr(samples, "check_all", check_slowly)


@when("I press Use the sample patient, and add a T1 scan in another tab meanwhile")
def add_meanwhile(api: TestClient, story: Story, monkeypatch: pytest.MonkeyPatch) -> None:
    meanwhile(
        monkeypatch, lambda: story.replies.append(add(api, story.case_id, "t1", good_scan(9)))
    )
    use_sample(api, story)


@when("I press Use the sample patient, and delete the case in another tab meanwhile")
def delete_meanwhile(api: TestClient, story: Story, monkeypatch: pytest.MonkeyPatch) -> None:
    meanwhile(monkeypatch, lambda: api.delete(f"/api/cases/{story.case_id}"))
    use_sample(api, story)


@when(parsers.parse('I rename the case to "{name}"'))
def rename(api: TestClient, story: Story, name: str) -> None:
    story.case_id = story.reply.json()["id"]
    assert api.patch(f"/api/cases/{story.case_id}", json={"name": name}).status_code == 200


@then("all four rows hold the sample's scans, ready to use")
def all_filled(api: TestClient, story: Story) -> None:
    assert story.reply.status_code == 200
    case = story.reply.json()
    assert case == api.get(f"/api/cases/{story.case_id}").json()
    assert [scan["scan_type"] for scan in case["scans"]] == list(TYPES)
    assert all(scan["is_sample"] for scan in case["scans"])
    assert (case["missing_scans"], case["scan_problems"]) == ([], [])
    for scan in case["scans"]:
        assert api.get(scan["preview_url"]).content.startswith(b"\x89PNG")


@then("the case is still a draft")
def still_draft(story: Story) -> None:
    assert story.reply.json()["status"] == "draft"


def is_offered(api: TestClient, story: Story) -> bool:
    case_id = story.case_id or story.reply.json()["id"]
    offered: bool = api.get(f"/api/cases/{case_id}").json()["can_add_sample"]
    return offered


@then("the sample is offered")
def offered(api: TestClient, story: Story) -> None:
    assert is_offered(api, story)


@then("the sample is no longer offered")
def not_offered(api: TestClient, story: Story) -> None:
    assert not is_offered(api, story)


@then("only the T1 scan from the other tab is kept")
def only_mine(db: Database, files: FileStore, story: Story) -> None:
    mine = story.replies[0].json()["id"]
    assert [(str(scan.id), scan.is_sample) for scan in saved_scans(db)] == [(mine, False)]
    assert {path.parent.name for path in saved_files(files)} == {mine}


@then("the T1 scan is mine and the other three are the sample's")
def one_is_mine(api: TestClient, story: Story) -> None:
    scans = api.get(f"/api/cases/{story.case_id}").json()["scans"]
    assert [scan["is_sample"] for scan in scans] == [False, True, True, True]


@pytest.fixture
def here(sample: SamplePatient) -> SamplePatient:
    has_sample(sample)
    return sample


def press(api: TestClient, case_id: str) -> tuple[int, str | None]:
    reply = api.post(f"/api/cases/{case_id}/sample-scans")
    return reply.status_code, reply.json().get("code")


@pytest.mark.usefixtures("here")
def test_pressing_twice_at_once_fills_the_case_once(
    api: TestClient, db: Database, files: FileStore, case_id: str
) -> None:
    with ThreadPoolExecutor(2) as tabs:
        replies = sorted(tabs.map(lambda _: press(api, case_id), range(2)))
    assert replies == [(200, None), (409, "case_not_blank")]
    assert len(saved_scans(db)) == 4
    assert len(saved_files(files)) == 8


@pytest.mark.usefixtures("here")
def test_a_disk_that_fills_up_halfway_leaves_nothing(
    api: TestClient, files: FileStore, case_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = FileStore.save
    saved: list[str] = []

    def save_two(store: FileStore, folder: str, finished: Path) -> None:
        if len(saved) == 2:
            raise OSError(28, "No space left on device")
        save(store, folder, finished)
        saved.append(folder)

    monkeypatch.setattr(FileStore, "save", save_two)
    assert press(api, case_id) == (503, "storage_unavailable")
    assert len(saved) == 2
    assert saved_files(files) == []


@pytest.mark.usefixtures("here")
def test_files_stay_when_postgres_may_have_saved_the_records(
    api: TestClient, files: FileStore, case_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def lose_postgres(*_: object, **__: object) -> None:
        raise OperationalError("insert", {}, Exception("connection lost"))

    monkeypatch.setattr(samples, "fill_slot", lose_postgres)
    assert press(api, case_id) == (503, "storage_unavailable")
    assert len(saved_files(files)) == 8


@pytest.mark.usefixtures("here")
def test_other_refusals_say_why(api: TestClient, db: Database, case_id: str) -> None:
    assert press(api, str(uuid4())) == (404, "case_not_found")
    assert press(api, "not-an-id") == (422, "invalid_request")
    change_case(db, case_id, owner_id=uuid4())
    assert press(api, case_id) == (404, "case_not_found")


def test_the_samples_files_are_cleaned_like_any_others(
    api: TestClient, here: SamplePatient, files: FileStore, case_id: str
) -> None:
    here.files[ScanType.T1].write_bytes(scan_naming("Jane Q Patient"))
    assert press(api, case_id) == (200, None)
    names = {path.name for path in saved_files(files)}
    assert names == {f"case-{case_id[:6]}_{kind}.nii.gz" for kind in TYPES} | {"preview.png"}
    assert not [path for path in saved_files(files) if b"Jane" in path.read_bytes()]


def test_one_missing_scan_means_no_sample(api: TestClient, here: SamplePatient) -> None:
    here.files[ScanType.FLAIR].unlink()
    assert api.post("/api/cases").json()["can_add_sample"] is False


@pytest.mark.usefixtures("here")
def test_each_file_goes_to_its_own_row(
    api: TestClient, db: Database, case_id: str, tmp_path: Path
) -> None:
    assert press(api, case_id) == (200, None)
    rows = {scan.scan_type: scan.fingerprint for scan in saved_scans(db)}

    for name, row in FILES.items():
        assert take_in(tmp_path / "sample" / name, tmp_path / "clean").fingerprint == rows[row]


def test_a_refused_sample_says_which_scan_and_why_in_the_log_only(
    api: TestClient, here: SamplePatient, case_id: str, caplog: pytest.LogCaptureFixture
) -> None:
    damage_one(here)

    assert press(api, case_id) == (503, "sample_unavailable")
    assert "The sample's t2 scan was refused: damaged" in caplog.text
    assert "UCSF" not in caplog.text

import logging
import os
from pathlib import Path

import pytest

from brainseg.file_store import store
from brainseg.file_store.store import FileStore


def save(files: FileStore, folder: str) -> None:
    with files.workspace() as workspace:
        finished = workspace / "finished"
        finished.mkdir()
        (finished / "scan").write_bytes(b"made up")
        files.save(folder, finished)


def test_a_saved_folder_can_be_read_until_it_is_deleted(files: FileStore) -> None:
    save(files, "cases/one/two")
    save(files, "cases/one/three")

    assert files.read("cases/one/two/scan") == b"made up"
    files.delete("cases/one/two")

    with pytest.raises(FileNotFoundError):
        files.read("cases/one/two/scan")
    assert files.read("cases/one/three/scan") == b"made up"


def test_unfinished_files_go_when_the_work_fails(files: FileStore) -> None:
    def fail() -> None:
        with files.workspace() as workspace:
            (workspace / "half").write_bytes(b"made up")
            raise ValueError("stopped halfway")

    with pytest.raises(ValueError, match="halfway"):
        fail()

    assert list(files.unfinished.iterdir()) == []


def test_deleting_something_already_gone_is_fine(
    files: FileStore, caplog: pytest.LogCaptureFixture
) -> None:
    files.delete("cases/one/two")

    assert caplog.text == ""


# "saved-2" only looks like it is inside "saved". An empty name is the saved folder itself:
# deleting it would delete every case.
@pytest.mark.parametrize("name", ["../other", "cases/../../other", "/other", "../saved-2", ""])
def test_a_name_that_leads_out_of_the_store_is_refused(files: FileStore, name: str) -> None:
    save(files, "cases/one/two")
    outside = files.root / "other"
    outside.mkdir()
    (outside / "keep").write_bytes(b"made up")

    with pytest.raises(ValueError, match="inside the store"):
        files.delete(name)
    with pytest.raises(ValueError, match="inside the store"):
        files.read(name)
    with pytest.raises(ValueError, match="inside the store"):
        save(files, name)

    assert (outside / "keep").exists()
    assert files.read("cases/one/two/scan") == b"made up"


def test_a_file_that_cannot_be_deleted_is_logged_without_its_name(
    files: FileStore, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    save(files, "cases/one/stuck")
    save(files, "cases/one/two")
    unlink = os.unlink

    def refuse_one(name: str, *, dir_fd: int | None = None) -> None:
        if os.stat(name, dir_fd=dir_fd).st_ino == stuck:
            raise PermissionError(f"Not allowed: {name}")
        unlink(name, dir_fd=dir_fd)

    stuck = (files.saved / "cases/one/stuck/scan").stat().st_ino
    monkeypatch.setattr(os, "unlink", refuse_one)

    with caplog.at_level(logging.WARNING):
        assert not files.delete("cases/one")

    # One stuck file doesn't keep the others.
    assert [path.parent.name for path in files.saved.rglob("scan")] == ["stuck"]
    assert len(caplog.records) == 1
    assert "PermissionError" in caplog.text
    assert "one" not in caplog.text


def test_everything_is_on_the_disk_before_and_after_the_folder_gets_its_name(
    files: FileStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A record will point at these files, so a power cut must not lose them or their name."""
    steps: list[str] = []
    rename = Path.rename

    def note_rename(path: Path, target: Path) -> Path:
        steps.append("rename")
        return rename(path, target)

    monkeypatch.setattr(store, "_force_to_disk", lambda place: steps.append(place.name))
    monkeypatch.setattr(Path, "rename", note_rename)

    save(files, "cases/one/two")

    assert steps == ["scan", "finished", "rename", "one", "cases", "saved", "files"]

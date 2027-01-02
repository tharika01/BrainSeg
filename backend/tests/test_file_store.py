import logging
import shutil
from pathlib import Path

import pytest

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


def test_a_file_that_cannot_be_deleted_is_logged_without_its_name(
    files: FileStore, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path) -> None:
        raise PermissionError(f"Not allowed: {path}")

    monkeypatch.setattr(shutil, "rmtree", refuse)

    with caplog.at_level(logging.WARNING):
        files.delete("cases/one/two")

    assert "PermissionError" in caplog.text
    assert "cases/one/two" not in caplog.text

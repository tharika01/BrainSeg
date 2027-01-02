import shutil
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from brainseg.tools import backup

STARTED = datetime(2027, 1, 2, 9, 30, tzinfo=UTC)
MODEL = Path("mlflow/files/run-1/artifacts/models/fold-0.pt")


@pytest.fixture
def data(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    for name in (MODEL, "labels/table.csv", "derived/answers/run-1.csv", "derived/patients.csv"):
        path = data / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"contents of {name}")
    (data / "raw").mkdir()
    (data / "raw/scan.nii.gz").write_text("a scan that can be downloaded again")
    with closing(sqlite3.connect(data / backup.DATABASE)) as database:
        database.execute("CREATE TABLE runs (name TEXT, status TEXT)")
        database.execute("INSERT INTO runs VALUES ('ResNet-18', 'FINISHED')")
        database.commit()
    return data


@pytest.fixture
def drive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Test folders share one real drive, so pretend this one is separate.
    monkeypatch.setattr(backup, "_same_drive", lambda *_: False)
    drive = tmp_path / "drive"
    drive.mkdir()
    return drive


def test_models_and_records_are_copied_but_scans_are_not(data: Path, drive: Path) -> None:
    made = backup.back_up(drive, STARTED, data)

    assert made == drive / "BrainSeg-backup-2027-01-02-093000"
    copied = {str(path.relative_to(made)) for path in made.rglob("*") if path.is_file()}
    assert copied == {
        "mlflow/mlflow.db",
        str(MODEL),
        "labels/table.csv",
        "derived/answers/run-1.csv",
        "derived/patients.csv",
    }
    assert (made / MODEL).read_bytes() == (data / MODEL).read_bytes()
    assert backup.unfinished_runs(made) == []


def test_runs_still_training_are_named(data: Path, drive: Path) -> None:
    with closing(sqlite3.connect(data / backup.DATABASE)) as database:
        database.execute("INSERT INTO runs VALUES ('DenseNet-121', 'RUNNING')")
        database.commit()

    assert backup.unfinished_runs(backup.back_up(drive, STARTED, data)) == ["DenseNet-121"]


def test_a_copy_that_differs_is_never_called_finished(
    data: Path, drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def copy_badly(_: Path, copy: Path) -> None:
        copy.write_text("damaged")

    monkeypatch.setattr(shutil, "copyfile", copy_badly)

    with pytest.raises(backup.BackupError, match="does not match"):
        backup.back_up(drive, STARTED, data)
    assert [path.suffix for path in drive.iterdir()] == [".unfinished"]


def test_an_earlier_backup_is_never_overwritten(data: Path, drive: Path) -> None:
    made = backup.back_up(drive, STARTED, data)
    (data / MODEL).write_text("a newer model")

    with pytest.raises(OSError, match="BrainSeg-backup"):
        backup.back_up(drive, STARTED, data)
    assert (made / MODEL).read_text() == f"contents of {MODEL}"


def test_a_missing_drive_is_refused(data: Path, tmp_path: Path) -> None:
    with pytest.raises(backup.BackupError, match="plugged in"):
        backup.back_up(tmp_path / "missing", STARTED, data)


def test_the_drive_holding_the_originals_is_refused(data: Path, tmp_path: Path) -> None:
    with pytest.raises(backup.BackupError, match="same drive"):
        backup.back_up(tmp_path, STARTED, data)


def test_a_full_drive_is_refused(data: Path, drive: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    usage = shutil.disk_usage(drive)._replace(free=10)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: usage)

    with pytest.raises(backup.BackupError, match="free space"):
        backup.back_up(drive, STARTED, data)
    assert list(drive.iterdir()) == []


def test_nothing_to_back_up_is_an_error(tmp_path: Path, drive: Path) -> None:
    with pytest.raises(backup.BackupError, match="no saved models"):
        backup.back_up(drive, STARTED, tmp_path)


def test_the_command_asks_for_a_drive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TO", raising=False)

    assert backup.main() == 1

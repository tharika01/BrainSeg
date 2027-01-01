"""Copy the trained models and their records to another drive, and check the copy."""

import hashlib
import logging
import os
import shutil
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing
from datetime import datetime
from pathlib import Path

from brainseg.paths import DATA

log = logging.getLogger(__name__)

DATABASE = Path("mlflow/mlflow.db")
# Everything else in data/ can be downloaded or computed again.
KEPT = ("mlflow", "labels", "derived/answers", "derived/patients.csv")


class BackupError(Exception):
    """The backup could not be made, or does not match the original."""


def back_up(drive: Path, started: datetime, data: Path = DATA) -> Path:
    """Copy what cannot be replaced into a new dated folder, and return that folder."""
    if not (data / DATABASE).is_file():
        raise BackupError(f"There are no saved models in {data / 'mlflow'}")
    files = list(_kept_files(data))
    _check_drive(drive, data, sum((data / file).stat().st_size for file in files))
    finished = drive / f"BrainSeg-backup-{started:%Y-%m-%d-%H%M%S}"
    # Renamed only after the check, so a half-made backup never looks like a good one.
    unfinished = finished.with_name(f"{finished.name}.unfinished")
    unfinished.mkdir()
    # The database goes first: every run it calls finished then has its files already.
    _copy_database(data / DATABASE, unfinished / DATABASE)
    for file in files:
        _copy_file(data / file, unfinished / file)
    return unfinished.rename(finished)


def unfinished_runs(backup: Path) -> list[str]:
    """Name the runs still training when the backup was made, which it holds only in part."""
    with closing(sqlite3.connect(backup / DATABASE)) as database:
        rows = database.execute("SELECT name FROM runs WHERE status = 'RUNNING' ORDER BY name")
        return [str(name) for (name,) in rows]


def _kept_files(data: Path) -> Iterator[Path]:
    for name in KEPT:
        kept = data / name
        for path in [kept] if kept.is_file() else sorted(kept.rglob("*")):
            # The database and its side files are copied separately, by SQLite itself.
            if path.is_file() and not path.name.startswith(DATABASE.name):
                yield path.relative_to(data)


def _check_drive(drive: Path, data: Path, size: int) -> None:
    if not drive.is_dir():
        raise BackupError(f"{drive} was not found. Is the drive plugged in?")
    if _same_drive(drive, data):
        raise BackupError(f"{drive} is on the same drive as the originals, so both could be lost")
    if shutil.disk_usage(drive).free < size + (data / DATABASE).stat().st_size:
        raise BackupError(f"{drive} does not have enough free space")


def _same_drive(one: Path, other: Path) -> bool:
    return one.stat().st_dev == other.stat().st_dev


def _copy_database(source: Path, copy: Path) -> None:
    copy.parent.mkdir(parents=True)
    # SQLite's own copy stays whole even while training writes to the original.
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(copy)) as database:
        original.backup(database)
        if database.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise BackupError("The copied MLflow database is damaged")


def _copy_file(source: Path, copy: Path) -> None:
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, copy)
    if _fingerprint(source) != _fingerprint(copy):
        raise BackupError(f"The copy of {source.name} does not match the original")


def _fingerprint(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main() -> int:
    """Back up to the drive named in TO, and say where the copy is."""
    drive = os.environ.get("TO")
    if not drive:
        log.error("Say which drive to use, for example: make backup TO=/Volumes/MyDrive")
        return 1
    try:
        backup = back_up(Path(drive), datetime.now().astimezone())
    except (BackupError, OSError) as error:
        log.error("No backup was made. %s", error)  # noqa: TRY400 (a traceback would hide the reason)
        return 1
    log.info("Backed up and checked: %s", backup)
    if running := unfinished_runs(backup):
        log.warning("Still training, so back up again afterwards: %s", ", ".join(running))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())

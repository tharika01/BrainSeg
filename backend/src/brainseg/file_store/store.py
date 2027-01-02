"""Keep scans, previews and later outlines in one folder that works like a cloud bucket."""

import fcntl
import logging
import os
import shutil
import sys
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from tempfile import mkdtemp

from brainseg.paths import DATA

log = logging.getLogger(__name__)


class FileStore:
    """Saves, reads and deletes files by name. A saved file never changes."""

    def __init__(self, root: Path) -> None:
        self.root = Path(os.path.normpath(root))
        self.saved = self.root / "saved"
        self.unfinished = self.root / "unfinished"

    @contextmanager
    def workspace(self) -> Iterator[Path]:
        """Lend a folder for files that aren't ready to keep, and delete it afterwards."""
        # It is on the same drive as the saved files, so saving is a rename: all or nothing.
        self.unfinished.mkdir(parents=True, exist_ok=True)
        folder = Path(mkdtemp(dir=self.unfinished))
        try:
            yield folder
        finally:
            _delete_folder(folder)

    def save(self, folder: str, finished: Path) -> None:
        """Move a finished folder of files into the store, under this name."""
        for file in finished.iterdir():
            _force_to_disk(file)
        _force_to_disk(finished)
        place = self._place_of(folder)
        place.parent.mkdir(parents=True, exist_ok=True)
        finished.rename(place)
        # The new name is written in the folder above, which may itself be new, and so on up.
        for parent in place.parents[: len(place.relative_to(self.root).parts)]:
            _force_to_disk(parent)

    def read(self, name: str) -> bytes:
        """Return a saved file."""
        return self._place_of(name).read_bytes()

    def delete(self, folder: str) -> bool:
        """Delete a saved folder, and say whether it is gone. The daily cleanup tries again."""
        return _delete_folder(self._place_of(folder))

    def _place_of(self, name: str) -> Path:
        """Return where a saved name lives, and refuse one that leads out of the saved folder."""
        # Our names are made from checked IDs, so this only stops a mistake elsewhere in the code.
        place = os.path.normpath(self.saved / name)
        if not place.startswith(f"{self.saved}{os.sep}"):
            msg = "A saved name must stay inside the store"
            raise ValueError(msg)
        return Path(place)

    def folders_unchanged_since(self, pattern: str, cutoff: datetime) -> list[str]:
        """Name the saved folders that match a pattern and haven't changed since a moment."""
        return [
            str(place.relative_to(self.saved)) for place in _old(self.saved.glob(pattern), cutoff)
        ]

    def delete_empty_folders(self, pattern: str, cutoff: datetime) -> None:
        """Delete the saved folders that match a pattern and have long had nothing in them."""
        for folder in _old(self.saved.glob(pattern), cutoff):
            with suppress(OSError):  # A folder that holds anything refuses to go
                folder.rmdir()

    def delete_unfinished_unchanged_since(self, cutoff: datetime) -> int:
        """Delete what a crash left half done. An upload still arriving changes its files."""
        return sum(_delete_folder(place) for place in _old(self.unfinished.glob("*"), cutoff))


def _old(places: Iterable[Path], cutoff: datetime) -> list[Path]:
    """Keep only folders. A Mac leaves files of its own, such as .DS_Store, wherever it looks."""
    return [place for place in places if place.is_dir() and _last_change(place) < cutoff]


def _delete_folder(folder: Path) -> bool:
    """Delete all that can be deleted, and say whether the folder is gone."""
    failures: set[str] = set()

    def carry_on(_: Callable[..., object], __: str, error: BaseException) -> None:
        # Something already gone is what we wanted. Another request may be deleting it too.
        if not isinstance(error, FileNotFoundError):
            failures.add(type(error).__name__)

    shutil.rmtree(folder, onexc=carry_on)
    if failures:
        # Only the kind of failure: a file's name says which case it belongs to.
        log.warning("Some files could not be deleted: %s", ", ".join(sorted(failures)))
    return not failures


def _last_change(folder: Path) -> datetime:
    """Return when anything in a folder last changed. One that has just gone counts as new."""
    try:
        latest = max(place.stat().st_mtime for place in (folder, *folder.rglob("*")))
    except FileNotFoundError:
        return datetime.now(UTC)
    return datetime.fromtimestamp(latest, UTC)


def _force_to_disk(place: Path) -> None:
    """Wait until a file or folder would survive a power cut: a record will point at it."""
    opened = os.open(place, os.O_RDONLY)
    try:
        if sys.platform == "darwin":
            # On a Mac, fsync can leave the data in the drive's own memory.
            fcntl.fcntl(opened, fcntl.F_FULLFSYNC)
        else:
            os.fsync(opened)
    finally:
        os.close(opened)


@cache
def file_store() -> FileStore:
    """Return the store this copy of the API uses."""
    return FileStore(DATA / "files")

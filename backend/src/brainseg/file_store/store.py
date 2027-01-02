"""Keep scans, previews and later outlines in one folder that works like a cloud bucket."""

import logging
import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from tempfile import mkdtemp

from brainseg.paths import DATA

log = logging.getLogger(__name__)


class FileStore:
    """Saves, reads and deletes files by name. A saved file never changes."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.saved = root / "saved"
        self.unfinished = root / "unfinished"

    @contextmanager
    def workspace(self) -> Iterator[Path]:
        """Lend a folder for files that aren't ready to keep, and delete it afterwards."""
        # It is on the same drive as the saved files, so saving is a rename: all or nothing.
        self.unfinished.mkdir(parents=True, exist_ok=True)
        folder = Path(mkdtemp(dir=self.unfinished))
        try:
            yield folder
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def save(self, folder: str, finished: Path) -> None:
        """Move a finished folder of files into the store, under this name."""
        for file in finished.iterdir():
            _force_to_disk(file)
        place = self.saved / folder
        place.parent.mkdir(parents=True, exist_ok=True)
        finished.rename(place)

    def read(self, name: str) -> bytes:
        """Return a saved file."""
        return (self.saved / name).read_bytes()

    def delete(self, folder: str) -> None:
        """Delete a saved folder. One that can't be deleted now is left for the daily cleanup."""
        try:
            shutil.rmtree(self.saved / folder)
        except FileNotFoundError:
            return
        except OSError as error:
            log.warning("A saved file could not be deleted: %s", type(error).__name__)

    def saved_before(self, pattern: str, moment: datetime) -> list[str]:
        """Name the saved folders matching a pattern that nothing has changed since a moment."""
        old = (place for place in self.saved.glob(pattern) if _last_change(place) < moment)
        return [str(place.relative_to(self.saved)) for place in old]

    def delete_unfinished_before(self, moment: datetime) -> int:
        """Delete what a crash left half done. An upload still arriving changes its files."""
        if not self.unfinished.exists():
            return 0
        old = [place for place in self.unfinished.iterdir() if _last_change(place) < moment]
        for place in old:
            shutil.rmtree(place, ignore_errors=True)
        return len(old)


def _last_change(folder: Path) -> datetime:
    """Return when anything in a folder last changed. One that has just gone counts as new."""
    try:
        latest = max(place.stat().st_mtime for place in (folder, *folder.rglob("*")))
    except FileNotFoundError:
        return datetime.now(UTC)
    return datetime.fromtimestamp(latest, UTC)


def _force_to_disk(file: Path) -> None:
    """Wait until the contents would survive a power cut, because a record will point at them."""
    with file.open("rb+") as opened:
        os.fsync(opened.fileno())


@cache
def file_store() -> FileStore:
    """Return the store this copy of the API uses."""
    return FileStore(DATA / "files")

"""Keep scans, previews and later outlines in one folder that works like a cloud bucket."""

import logging
import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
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


def _force_to_disk(file: Path) -> None:
    """Wait until the contents would survive a power cut, because a record will point at them."""
    with file.open("rb+") as opened:
        os.fsync(opened.fileno())


@cache
def file_store() -> FileStore:
    """Return the store this copy of the API uses."""
    return FileStore(DATA / "files")

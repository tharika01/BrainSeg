"""Delete files that nothing points to. A crash leaves some, and so does a file that was in use."""

import asyncio
import logging
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from itertools import batched

from starlette.concurrency import run_in_threadpool

from brainseg.api.scans.service import still_needed
from brainseg.database.connection import Database, database
from brainseg.file_store.places import EVERY_CASE_FOLDER, EVERY_FILE_FOLDER, file_id_of
from brainseg.file_store.store import FileStore, file_store

log = logging.getLogger(__name__)

BETWEEN_CLEANUPS = timedelta(days=1)
# Files are saved just before their record is, so a new file without one is probably an upload
# in progress. No upload lasts a day.
OLD_ENOUGH = timedelta(days=1)
# Postgres limits how much one question can list.
AT_ONCE = 1000


def clean_up(db: Database, files: FileStore) -> int:
    """Delete old files that no record points to. Return how many folders of files went."""
    cutoff = datetime.now(UTC) - OLD_ENOUGH
    removed = files.delete_unfinished_unchanged_since(cutoff)
    for folders in batched(files.folders_unchanged_since(EVERY_FILE_FOLDER, cutoff), AT_ONCE):
        removed += _delete_unused(db, files, folders)
    files.delete_empty_folders(EVERY_CASE_FOLDER, cutoff)
    return removed


def _delete_unused(db: Database, files: FileStore, folders: Iterable[str]) -> int:
    by_id = {file_id: folder for folder in folders if (file_id := file_id_of(folder))}
    with db.transaction("The cleanup couldn't ask which files are needed") as session:
        needed = still_needed(session, by_id)
    return sum(files.delete(folder) for file_id, folder in by_id.items() if file_id not in needed)


async def clean_up_daily() -> None:
    """Clean up now and then once a day, for as long as the API runs."""
    while True:
        try:
            removed = await run_in_threadpool(clean_up, database(), file_store())
            log.info("The cleanup removed %d unused folders", removed)
        except Exception as error:  # noqa: BLE001 (one bad day must not end the daily cleanup)
            log.warning("The cleanup will try again tomorrow: %s", type(error).__name__)
        await asyncio.sleep(BETWEEN_CLEANUPS.total_seconds())

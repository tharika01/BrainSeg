"""What the addresses share: the database, the file store and how to say a file failed."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends

from brainseg.database.connection import Database, database
from brainseg.file_store.store import FileStore, file_store
from brainseg.storage_errors import StorageUnavailableError

Db = Annotated[Database, Depends(database)]
Files = Annotated[FileStore, Depends(file_store)]


@contextmanager
def report_file_failure_as(message: str) -> Iterator[None]:
    """Say `message` if the disk is full, missing or can't be read."""
    try:
        yield
    except OSError as error:
        raise StorageUnavailableError(message) from error

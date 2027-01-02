"""What the addresses share: the database, the file store and how to say a file failed."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends

from brainseg.database.connection import Database, database
from brainseg.errors import StorageUnavailableError
from brainseg.file_store.store import FileStore, file_store

Db = Annotated[Database, Depends(database)]
Files = Annotated[FileStore, Depends(file_store)]


@contextmanager
def files_or(failure: str) -> Iterator[None]:
    """Say `failure` if the disk is full, missing or can't be read."""
    try:
        yield
    except OSError as error:
        raise StorageUnavailableError(failure) from error

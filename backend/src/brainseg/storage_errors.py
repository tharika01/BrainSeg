"""The failure shared by everything that keeps data. It knows nothing about the web."""


class StorageUnavailableError(Exception):
    """Postgres or the file store didn't answer. The message names what we couldn't do."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

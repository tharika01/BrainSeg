"""Do something small every few seconds while a worker is busy with something long."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from threading import Event, Thread

from brainseg.storage_errors import StorageUnavailableError


@contextmanager
def repeating(act: Callable[[], bool], seconds: float) -> Iterator[None]:
    """Repeat this in the background until it returns false, or until the work inside ends."""
    is_over = Event()

    def keep_going() -> None:
        while not is_over.wait(seconds):
            # If Postgres is away for a moment, the next time may still be soon enough.
            with suppress(StorageUnavailableError):
                if not act():
                    return

    background = Thread(target=keep_going, daemon=True)
    background.start()
    try:
        yield
    finally:
        is_over.set()
        background.join()

"""Make two database steps really overlap, instead of hoping that they do."""

from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager

from sqlalchemy import event

from brainseg.database.connection import Database
from tests.helpers.uploading import someone_waits, wait_until


@contextmanager
def just_before_saving(db: Database, act: Callable[[], object]) -> Iterator[Callable[[], None]]:
    """Give a way to pick the next database step. It does `act` while it holds all its locks."""
    waiting: list[Callable[[], object]] = []

    def act_once(_: object) -> None:
        # Taken off the list first, because what it does may use the database too.
        if waiting:
            waiting.pop()()

    event.listen(db.engine, "commit", act_once)
    try:
        yield lambda: waiting.append(act)
    finally:
        event.remove(db.engine, "commit", act_once)


def overlap[First, Second](
    db: Database, first: Callable[[], First], second: Callable[[], Second]
) -> tuple[First, Second]:
    """Do two things at the same moment. The second waits for a lock that the first still holds."""
    with ThreadPoolExecutor(1) as other_tab:
        pressed: list[Future[Second]] = []

        def see_the_second_wait() -> None:
            pressed.append(other_tab.submit(second))
            wait_until(lambda: someone_waits(db))

        with just_before_saving(db, see_the_second_wait) as pick_next_step:
            pick_next_step()
            done = first()
            return done, pressed[0].result()

"""Make two database steps really overlap, instead of hoping that they do."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import event

from brainseg.database.connection import Database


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

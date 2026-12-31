"""Prepare the next few items in the background while the current one is used."""

from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor


def prepare_ahead[Item, Ready](
    prepare: Callable[[Item], Ready], items: Iterable[Item], ahead: int = 6
) -> Iterator[Ready]:
    """Yield each prepared item in order, holding only a few in memory at once."""
    with ThreadPoolExecutor(ahead) as pool:
        waiting: deque[Future[Ready]] = deque()
        for item in items:
            waiting.append(pool.submit(prepare, item))
            if len(waiting) == ahead:
                yield waiting.popleft().result()
        while waiting:
            yield waiting.popleft().result()

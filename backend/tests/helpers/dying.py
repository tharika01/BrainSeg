"""End a program at one chosen moment, as a crash would."""

import os
import signal
from collections.abc import Callable


def die(*_: object) -> None:
    """End this program now. Nothing can catch this, so no tidying up happens either."""
    os.kill(os.getpid(), signal.SIGKILL)


def die_at(owner: object, name: str, *, afterwards: bool) -> None:
    """Replace one step with a sudden end, before or after the step does its work."""
    step: Callable[..., object] = getattr(owner, name)

    def do_and_die(*given: object) -> None:
        if afterwards:
            step(*given)
        die()

    setattr(owner, name, do_and_die)

"""Run a worker as a program of its own, and stop it cleanly."""

import logging
import signal
import sys
from types import FrameType

from brainseg.workers.loop import Worker

log = logging.getLogger(__name__)


def run_until_stopped[Models](worker: Worker[Models]) -> None:
    """Work until Ctrl-C, or until the computer asks the program to stop."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    signal.signal(signal.SIGTERM, _stop)
    log.info("The %s worker is ready", worker.jobs.queue)
    try:
        worker.run()
    except KeyboardInterrupt:
        log.info("The %s worker has stopped", worker.jobs.queue)


def _stop(_: int, __: FrameType | None) -> None:
    """Stop as Ctrl-C does, so a job in progress is handed back."""
    sys.exit(0)

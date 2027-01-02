"""What every worker does, whichever models it runs: find a job, do it, look for the next."""

import logging
import time
import traceback
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from brainseg.releases.models import ReleaseNotReadyError
from brainseg.storage_errors import StorageUnavailableError
from brainseg.workers.queue import JobQueue, Loan, LoanOverError
from brainseg.workers.repeating import repeating
from brainseg.workers.reports import report_alive

log = logging.getLogger(__name__)

# Postgres says at once when there is a new job. This is in case the message got lost.
LOOK_EVERY = 5.0
# Well within the minute a loan lasts, so a few lost renewals do no harm.
RENEW_EVERY = 5.0
# The same for the minute after which the page says that nobody is there.
REPORT_EVERY = 5.0


class Worker[Models]:
    """Does the jobs of one queue, one at a time, oldest first."""

    def __init__(
        self,
        jobs: JobQueue,
        load_models: Callable[[int], Models],
        work: Callable[[JobQueue, Loan, Models], None],
    ) -> None:
        self.jobs = jobs
        self.load_models = load_models
        self.work = work
        self.loaded: tuple[int, Models] | None = None
        self.last_problem = ""
        self.cannot_load: int | None = None
        # It runs, but can't take jobs. To someone who waits, that is the same as not running.
        self.is_stuck = False

    def run(self) -> None:
        """Do jobs until someone stops the program."""
        with suppress(StorageUnavailableError):
            self._report()
        # These reports end with the loop below, so a worker that died never seems alive.
        with repeating(self._report, REPORT_EVERY):
            while True:
                try:
                    self._run_while_connected()
                except StorageUnavailableError as error:
                    self.is_stuck = True
                    log.warning("Trying again in a few seconds: %s", error)
                    time.sleep(LOOK_EVERY)

    def _report(self) -> bool:
        if not self.is_stuck:
            report_alive(self.jobs.db, self.jobs.queue)
        return True

    def _run_while_connected(self) -> None:
        # Listening starts before the first look, so no job can slip in between.
        with self.jobs.listen() as wait_for_a_job:
            while True:
                while self.do_next():
                    pass
                wait_for_a_job(LOOK_EVERY)

    def do_next(self) -> bool:
        """Do the oldest waiting job, and say whether there was one this worker could take."""
        if failed := self.jobs.fail_used_up():
            log.error("Every try ended early. Analyses failed: %d", failed)
        release = self.jobs.next_release()
        # Loading a release for the first time can be slow, and that isn't being stuck.
        self.is_stuck = release is not None and release == self.cannot_load
        models = None if release is None else self._load(release)
        if release is None or models is None:
            return False
        loan = self.jobs.borrow(release)
        if loan is None:
            return False
        with repeating(lambda: self.jobs.renew(loan), RENEW_EVERY):
            self._try(loan, models)
        return True

    def _load(self, release: int) -> Models | None:
        """Get a release's models ready before borrowing a job, because loading can be slow."""
        if self.loaded and self.loaded[0] == release:
            return self.loaded[1]
        # Let go of the old ones first. Two sets may not fit on one graphics card.
        self.loaded = None
        try:
            models = self.load_models(release)
        except Exception as error:  # noqa: BLE001 (whatever is wrong, the jobs must stay untouched)
            # Only our own errors have words that are safe to log.
            why = str(error) if isinstance(error, ReleaseNotReadyError) else _where(error)
            self.cannot_load, self.is_stuck = release, True
            self._log_once(f"Taking no jobs, because release {release} won't load: {why}")
            return None
        self.loaded = release, models
        self.last_problem = ""
        self.cannot_load, self.is_stuck = None, False
        log.info("Release %d is loaded", release)
        return models

    def _log_once(self, problem: str) -> None:
        """Say what is wrong once, not every few seconds."""
        if problem != self.last_problem:
            log.error("%s", problem)
        self.last_problem = problem

    def _try(self, loan: Loan, models: Models) -> None:
        try:
            self.work(self.jobs, loan, models)
        except LoanOverError:
            log.info("A result came too late and was not saved")
        except Exception as error:  # noqa: BLE001 (one bad job must not stop the others)
            log.error("Try %d of a job failed: %s", loan.number, _where(error))  # noqa: TRY400 (a traceback could hold patient data)
            self.jobs.hand_back(loan)
        except BaseException:
            # Someone stopped the program. The next one needn't wait for the loan to run out.
            with suppress(StorageUnavailableError):
                self.jobs.hand_back(loan)
            raise


def _where(error: BaseException) -> str:
    """Name the kind of error and the line it came from. Its message could hold patient data."""
    *_, last = traceback.extract_tb(error.__traceback__)
    return f"{type(error).__name__} at {Path(last.filename).name}:{last.lineno}"

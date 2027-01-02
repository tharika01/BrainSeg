"""The outline worker: checks the four scans and finds the tumor. Run with `make outline-worker`."""

import logging
from uuid import UUID, uuid4

import numpy as np
from sqlalchemy import select

from brainseg.database.connection import Database, database
from brainseg.database.records import (
    AnalysisScanRecord,
    AnalysisStatus,
    Queue,
    Result,
    Step,
)
from brainseg.file_store.places import OUTLINE, outline_folder
from brainseg.file_store.store import FileStore, file_store
from brainseg.releases.models import FindTumor, load_tumor_finder
from brainseg.scan_files.hospital_scans import Outline, Scans
from brainseg.scan_files.nifti import save_image
from brainseg.workers.loop import Worker
from brainseg.workers.queue import JobQueue, Loan, LoanOverError, pass_on
from brainseg.workers.running import RunningAnalysis
from brainseg.workers.saved_outline import size_of
from brainseg.workers.saved_scans import UnusableScansError, read_saved_scans
from brainseg.workers.stopping import run_until_stopped

log = logging.getLogger(__name__)

WHY_NO_TYPE = "We skipped Identify type, because there was no outline to study."


def outline_worker(db: Database, files: FileStore) -> Worker[FindTumor]:
    """Return a worker that loads the real models of each release."""
    return Worker(JobQueue(db, Queue.OUTLINE), load_tumor_finder, OutlineWork(files))


class OutlineWork:
    """What the outline worker does with one job."""

    def __init__(self, files: FileStore) -> None:
        self.files = files

    def __call__(self, jobs: JobQueue, loan: Loan, find_tumor: FindTumor) -> None:
        """Check the scans, outline the tumor and save it. No database step stays open meanwhile."""
        try:
            scans = self._check_scans(jobs, loan)
        except UnusableScansError as error:
            with jobs.save_under(loan) as running:
                running.end(AnalysisStatus.FAILED)
            # Only now, because a worker that is late may find files gone that nobody needs.
            log.error("An analysis failed at Check scans: %s", error)  # noqa: TRY400 (the reason is enough)
            return
        with jobs.save_under(loan) as running:
            running.finish(Step.CHECK_SCANS)
            running.begin(Step.FIND_TUMOR)
        outline = find_tumor(scans.volumes)
        if outline.any():
            self._save(jobs, loan, outline, scans)
        else:
            with jobs.save_under(loan) as running:
                _end_without_tumor(running)

    def _check_scans(self, jobs: JobQueue, loan: Loan) -> Scans:
        with jobs.db.transaction("The scans couldn't be looked up") as session:
            query = select(AnalysisScanRecord).where(
                AnalysisScanRecord.analysis_id == loan.analysis_id
            )
            used = session.scalars(query).all()
        return read_saved_scans(self.files, loan.case_id, used)

    def _save(self, jobs: JobQueue, loan: Loan, outline: Outline, scans: Scans) -> None:
        """Save the file, then its record, so a record never points at nothing."""
        outline_id = uuid4()
        folder = self._save_file(loan.case_id, outline_id, outline, scans)
        try:
            with jobs.save_under(loan) as running:
                running.analysis.outline_id = outline_id
                running.analysis.volume_ml = size_of(outline)
                running.finish(Step.FIND_TUMOR)
                pass_on(running, Queue.TYPE)
        except LoanOverError:
            self.files.delete(folder)
            raise
        # After any other failure we can't know whether the record was saved. The file stays, and
        # the daily cleanup deletes it if nothing points to it.

    def _save_file(self, case_id: UUID, outline_id: UUID, outline: Outline, scans: Scans) -> str:
        folder = outline_folder(case_id, outline_id)
        with self.files.workspace() as workspace:
            finished = workspace / "outline"
            finished.mkdir()
            save_image(outline.astype(np.uint8), scans.affine, finished / OUTLINE)
            self.files.save(folder, finished)
        return folder


def _end_without_tumor(running: RunningAnalysis) -> None:
    # The sentence below is the explanation, so that step is done. Only Identify type never ran.
    running.finish(Step.EXPLAIN)
    running.end(AnalysisStatus.DONE, result=Result.NO_TUMOR_DETECTED, explanation=WHY_NO_TYPE)


if __name__ == "__main__":
    run_until_stopped(outline_worker(database(), file_store()))

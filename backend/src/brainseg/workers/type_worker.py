"""The type worker: identifies the type and explains the result. Run with `make type-worker`."""

import logging
from collections.abc import Sequence

from brainseg.database.connection import Database, database
from brainseg.database.records import (
    AnalysisRecord,
    AnalysisScanRecord,
    AnalysisStatus,
    Queue,
    Step,
)
from brainseg.file_store.store import FileStore, file_store
from brainseg.releases.decision import Confidences, decide
from brainseg.releases.models import TypeModels, load_type_models
from brainseg.workers.explanation import explain
from brainseg.workers.loop import Worker
from brainseg.workers.queue import JobQueue, Loan
from brainseg.workers.saved_outline import UnusableOutlineError, read_saved_outline
from brainseg.workers.saved_scans import UnusableScansError, read_saved_scans
from brainseg.workers.stopping import run_until_stopped

log = logging.getLogger(__name__)


def type_worker(db: Database, files: FileStore) -> Worker[TypeModels]:
    """Return a worker that loads the real models of each release."""
    return Worker(JobQueue(db, Queue.TYPE), load_type_models, TypeWork(files))


class TypeWork:
    """What the type worker does with one job."""

    def __init__(self, files: FileStore) -> None:
        self.files = files

    def __call__(self, jobs: JobQueue, loan: Loan, models: TypeModels) -> None:
        """Ask both models, then save one result. No database step stays open meanwhile."""
        analysis, used = _look_up(jobs, loan)
        try:
            radiomics, densenet = self._ask(models, analysis, used)
        except (UnusableScansError, UnusableOutlineError) as error:
            with jobs.save_under(loan) as running:
                running.end(AnalysisStatus.FAILED)
            # Only now, because a worker that is late may find files gone that nobody needs.
            log.error("An analysis failed at Identify type: %s", error)  # noqa: TRY400 (the reason is enough)
            return
        with jobs.save_under(loan) as running:
            running.analysis.model_answers = [
                _as_saved("radiomics", radiomics),
                _as_saved("densenet", densenet),
            ]
            running.finish(Step.IDENTIFY_TYPE)
            running.begin(Step.EXPLAIN)
        volume_ml = _volume_of(analysis)
        decision = decide(radiomics, densenet, volume_ml, models.rule)
        explanation = explain(decision, volume_ml)
        with jobs.save_under(loan) as running:
            running.analysis.confidence = decision.confidence
            running.analysis.uncertain_because = decision.uncertain_because
            # The page names this limit, and a later release has another.
            running.analysis.size_limit_ml = models.rule.size_limit_ml
            running.end(AnalysisStatus.DONE, result=decision.result, explanation=explanation)

    def _ask(
        self, models: TypeModels, analysis: AnalysisRecord, used: Sequence[AnalysisScanRecord]
    ) -> tuple[Confidences, Confidences]:
        scans = read_saved_scans(self.files, analysis.case_id, used)
        if analysis.outline_id is None:
            raise UnusableOutlineError("There is no outline")
        outline = read_saved_outline(
            self.files, analysis.case_id, analysis.outline_id, _volume_of(analysis)
        )
        return models.radiomics(scans.volumes, outline), models.densenet(scans.volumes, outline)


def _look_up(jobs: JobQueue, loan: Loan) -> tuple[AnalysisRecord, Sequence[AnalysisScanRecord]]:
    with jobs.save_under(loan) as running:
        # An earlier try may have got as far as saving these, and this one starts again.
        running.analysis.model_answers = None
        return running.analysis, list(running.analysis.scans)


def _volume_of(analysis: AnalysisRecord) -> float:
    return analysis.volume_ml or 0.0


def _as_saved(model: str, answer: Confidences) -> dict[str, object]:
    return {"model": model, **{kind.value: confidence for kind, confidence in answer.items()}}


if __name__ == "__main__":
    run_until_stopped(type_worker(database(), file_store()))

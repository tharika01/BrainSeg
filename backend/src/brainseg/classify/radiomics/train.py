"""Train the radiomics models and record each as a run. Run with `make train-radiomics`."""

import logging
import tempfile
from collections.abc import Sequence
from pathlib import Path

import joblib
import mlflow

from brainseg.classify.radiomics.measure import read_measurements
from brainseg.classify.radiomics.model import (
    Classifier,
    Train,
    cross_validate,
    train_logistic,
    train_trees,
)
from brainseg.classify.scoring.answers import ANSWERS, Answers, Numbers, development_patients
from brainseg.classify.scoring.scores import all_scores, improvement, only
from brainseg.classify.scoring.tracking import RECORDS, record_answers, tracked_run
from brainseg.patients.table import PatientRow, read_table

EXPERIMENT = "004-radiomics-first-model"
SEED = 0
MODELS: dict[str, Train] = {"logistic regression": train_logistic, "boosted trees": train_trees}

log = logging.getLogger(__name__)


def save_models(models: Sequence[Classifier]) -> None:
    """Attach the five trained copies to the current run."""
    with tempfile.TemporaryDirectory() as folder:
        for fold, model in enumerate(models):
            joblib.dump(model, Path(folder) / f"fold-{fold}.joblib")
        mlflow.log_artifacts(folder, "models")


def train_and_record(
    name: str,
    patients: list[PatientRow],
    measurements: Numbers,
    records: Path = RECORDS,
    answers_folder: Path = ANSWERS,
) -> Answers:
    """Train one kind of model through all five folds and save everything about it."""
    kind = name.split(",", maxsplit=1)[0]
    settings = {
        "model": kind,
        "seed": SEED,
        "patients": len(patients),
        "measurements": measurements.shape[1],
    }
    with tracked_run(EXPERIMENT, name, settings, records) as run_id:
        answers, models = cross_validate(patients, measurements, MODELS[kind])
        record_answers(answers, run_id, answers_folder)
        save_models(models)
    log.info("\n%s (run %s)", name, run_id)
    for score_name, score in all_scores(answers).items():
        log.info("  %s: %s", score_name, score)
    return answers


def main() -> None:
    """Compare both kinds of model, then check whether the flagged labels matter."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    patients, measurements = read_measurements(development_patients(read_table()))
    logistic = train_and_record("logistic regression", patients, measurements)
    trees = train_and_record("boosted trees", patients, measurements)
    log.info("\nTrees compared with logistic regression: %s", improvement(trees, logistic))

    unflagged = [patient.flag == "" for patient in patients]
    kept = [patient for patient in patients if not patient.flag]
    without = train_and_record(
        "logistic regression, without flagged labels", kept, measurements[unflagged]
    )
    same_patients = only(logistic, unflagged)
    log.info("Leaving out flagged labels: %s", improvement(without, same_patients))


if __name__ == "__main__":
    main()

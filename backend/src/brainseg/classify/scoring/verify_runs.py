"""Recount every saved run from its answers alone. Run with `make verify-runs`."""

import csv
import logging
import sys
from collections import Counter
from pathlib import Path

import mlflow
from mlflow.entities import Run
from sklearn.metrics import balanced_accuracy_score, recall_score

from brainseg.classify.scoring.answers import ANSWERS, GUESSING
from brainseg.classify.scoring.tracking import (
    CROSS_VALIDATION,
    HOSPITAL_CHECK,
    RECORDS,
    use_records,
)
from brainseg.patients.table import LABEL_TABLE

log = logging.getLogger(__name__)
Row = dict[str, str]


def read_rows(path: Path) -> list[Row]:
    """Read a CSV file as plain text."""
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def patient_problems(answers: list[Row], table: list[Row]) -> list[str]:
    """Check that every answer is about a development patient, given once, by the right fold."""
    problems = []
    if any(count > 1 for count in Counter(row["patient_id"] for row in answers).values()):
        problems.append("a patient has two answers")
    expected = {r["patient_id"]: (r["fold"], r["tumor_type"]) for r in table if r["fold"]}
    if any(expected.get(r["patient_id"]) != (r["fold"], r["tumor_type"]) for r in answers):
        problems.append("an answer does not match the label table")
    return problems


def score_problems(answers: list[Row], metrics: dict[str, float]) -> list[str]:
    """Recount the scores with scikit-learn and compare them with the saved ones."""
    types = ["Glioblastoma", "Astrocytoma", "Oligodendroglioma"]
    truth = [row["tumor_type"] for row in answers]
    named = [max(types, key=lambda name: float(row[name])) for row in answers]
    recounted = {"all balanced accuracy": balanced_accuracy_score(truth, named)}
    shares = recall_score(truth, named, labels=types, average=None, zero_division=0)
    recounted |= {f"all {name}": share for name, share in zip(types, shares, strict=True)}
    return [
        f"{name} is {metrics[name]:.4f} in MLflow but {value:.4f} when recounted"
        for name, value in recounted.items()
        if abs(metrics[name] - value) > 1e-9  # noqa: PLR2004 (rounding only)
    ]


def check_run(run: Run, table: list[Row], folder: Path = ANSWERS) -> list[str]:
    """List everything wrong with one saved run."""
    answers = read_rows(folder / f"{run.info.run_id}.csv")
    metrics = run.data.metrics
    log.info(
        "%s: %d patients, balanced accuracy %.0f%% (%.0f%% to %.0f%%)%s",
        run.info.run_name,
        len(answers),
        100 * metrics["all balanced accuracy"],
        100 * metrics["all balanced accuracy low"],
        100 * metrics["all balanced accuracy high"],
        "" if metrics["all balanced accuracy low"] > GUESSING else ", NO BETTER THAN GUESSING",
    )
    return patient_problems(answers, table) + score_problems(answers, metrics)


def finished_runs(folder: Path = RECORDS) -> list[Run]:
    """Return every finished run that saved answers to recount."""
    use_records(folder)
    return [
        run
        for kind in (CROSS_VALIDATION, HOSPITAL_CHECK)
        for run in mlflow.search_runs(
            search_all_experiments=True,
            filter_string=f"attributes.status = 'FINISHED' and tags.kind = '{kind}'",
            output_format="list",
        )
    ]


def main() -> None:
    """Check every finished run, and fail if any score cannot be reproduced."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    runs = finished_runs()
    table = read_rows(LABEL_TABLE)
    problems = [f"{run.info.run_name}: {p}" for run in runs for p in check_run(run, table)]
    if problems or not runs:
        sys.exit("\n".join(problems) or "There are no finished runs to check")
    log.info("All %d runs reproduced from their saved answers", len(runs))


if __name__ == "__main__":
    main()

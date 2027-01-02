import csv
from dataclasses import replace
from pathlib import Path

import joblib
import mlflow
import numpy as np
import pytest

from brainseg.classify.radiomics.train import EXPERIMENT, train_and_record
from brainseg.classify.scoring import tracking
from brainseg.classify.scoring.answers import Answers, type_places
from brainseg.classify.scoring.verify_runs import (
    check_run,
    finished_runs,
    patient_problems,
    score_problems,
)
from tests.helpers.cohort import cohort, easy_measurements, sure_of


@pytest.fixture(autouse=True)
def fixed_data_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tracking, "table_version", lambda: "test-table")


def test_a_run_saves_everything_needed_to_trust_and_reuse_it(tmp_path: Path) -> None:
    patients = cohort()
    measurements = easy_measurements(patients)
    records, answers_folder = tmp_path / "mlflow", tmp_path / "answers"

    answers = train_and_record(
        "logistic regression", patients, measurements, records, answers_folder
    )

    (run,) = mlflow.search_runs(experiment_names=[EXPERIMENT], output_format="list")
    assert run.info.status == "FINISHED"
    assert run.data.params["patients"] == "60"
    assert run.data.tags["data version"] == "test-table"
    assert run.data.tags["code version"] != "unknown"
    assert run.data.metrics["all balanced accuracy"] > 0.9

    saved = mlflow.artifacts.download_artifacts(
        run_id=run.info.run_id, artifact_path="models/fold-2.joblib", dst_path=str(tmp_path)
    )
    held_back = np.array([patient.fold == 2 for patient in patients])
    again = joblib.load(saved).predict_proba(measurements[held_back])
    assert np.array_equal(again, answers.confidence[held_back])

    table = [{"patient_id": p.patient_id, "fold": str(p.fold), "tumor_type": str(p.tumor_type)}
             for p in patients]  # fmt: skip
    assert check_run(run, table, answers_folder) == []


def test_no_patient_is_named_in_mlflow(tmp_path: Path) -> None:
    patients = [replace(p, patient_id=f"SECRET{p.patient_id}") for p in cohort()]
    train_and_record(
        "logistic regression", patients, easy_measurements(patients), tmp_path / "mlflow", tmp_path
    )

    assert next(tmp_path.glob("*.csv")).read_text().count("SECRET") == 60
    for path in (tmp_path / "mlflow").rglob("*"):
        assert path.is_dir() or b"SECRET" not in path.read_bytes()


def test_a_failed_run_is_kept_and_marked(tmp_path: Path) -> None:
    def fail() -> None:
        with tracking.tracked_run("004", "broken", {}, tmp_path):
            raise RuntimeError("training broke")

    with pytest.raises(RuntimeError):
        fail()

    (run,) = mlflow.search_runs(experiment_names=["004"], output_format="list")
    assert run.info.status == "FAILED"


def test_hospital_checks_are_recounted_too(tmp_path: Path) -> None:
    patients = cohort()
    answers = Answers(patients, sure_of(type_places(patients).tolist()))
    for kind in (tracking.CROSS_VALIDATION, tracking.HOSPITAL_CHECK, "something else"):
        with tracking.tracked_run("any", kind, {}, tmp_path) as run_id:
            tracking.record_answers(answers, run_id, tmp_path, kind=kind)

    found = {run.info.run_name for run in finished_runs(tmp_path)}

    assert found == {tracking.CROSS_VALIDATION, tracking.HOSPITAL_CHECK}


def test_recounting_notices_wrong_scores_and_wrong_patients() -> None:
    row = {"patient_id": "a", "fold": "0", "tumor_type": "Glioblastoma"}
    row |= {"Glioblastoma": "0.9", "Astrocytoma": "0.1", "Oligodendroglioma": "0"}
    locked = {"patient_id": "a", "fold": "", "tumor_type": "Glioblastoma"}
    good = {"all balanced accuracy": 1.0, "all Glioblastoma": 1.0}
    good |= {"all Astrocytoma": 0.0, "all Oligodendroglioma": 0.0}

    assert patient_problems([row], [row]) == []
    assert patient_problems([row, row], [row])
    assert patient_problems([row], [locked])
    other = row | {"patient_id": "b", "tumor_type": "Astrocytoma"}
    half = good | {"all balanced accuracy": 0.5}
    assert score_problems([row, other], half) == []
    assert score_problems([row, other], good)


def test_csv_answers_keep_full_precision(tmp_path: Path) -> None:
    patients = cohort()
    answers = train_and_record(
        "logistic regression", patients, easy_measurements(patients), tmp_path / "m", tmp_path
    )
    with next(tmp_path.glob("*.csv")).open() as file:
        first = next(csv.DictReader(file))

    assert float(first["Glioblastoma"]) == answers.confidence[0, 0]


def test_the_newest_finished_run_is_found_and_failed_ones_are_not(tmp_path: Path) -> None:
    with tracking.tracked_run("e", "model", {}, tmp_path):
        pass
    with tracking.tracked_run("e", "model", {}, tmp_path) as newest:
        pass
    with pytest.raises(RuntimeError), tracking.tracked_run("e", "model", {}, tmp_path):
        raise RuntimeError

    assert tracking.latest_run("e", "model", tmp_path) == newest
    with pytest.raises(LookupError):
        tracking.latest_run("e", "other", tmp_path)

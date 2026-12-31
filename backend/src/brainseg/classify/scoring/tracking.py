"""Save every training run in MLflow, on this computer only (ADR 0005)."""

import os
import shutil
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

# Set before the import, so MLflow never reports its use to anyone.
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
os.environ["DO_NOT_TRACK"] = "true"
os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
import mlflow

from brainseg.classify.scoring.answers import ANSWERS, Answers, write_answers
from brainseg.classify.scoring.scores import all_scores
from brainseg.outlines.model import OUTLINE_VERSION
from brainseg.paths import DATA
from brainseg.patients.table import table_version

RECORDS = DATA / "mlflow"
CROSS_VALIDATION = "cross-validation"
HOSPITAL_CHECK = "hospital check"


def code_version() -> str:
    """Return the Git commit, marked when there are changes it does not include."""
    git = shutil.which("git") or "git"
    command = [git, "describe", "--always", "--abbrev=12", "--dirty", "--exclude=*"]
    found = subprocess.run(  # noqa: S603 (fixed command, no outside input)
        command, capture_output=True, text=True, check=False, cwd=Path(__file__).parent
    )
    return found.stdout.strip() or "unknown"


def use_records(folder: Path = RECORDS) -> None:
    """Keep MLflow's database and files in this folder."""
    folder.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{folder / 'mlflow.db'}")


@contextmanager
def tracked_run(
    experiment: str, name: str, settings: Mapping[str, object], folder: Path = RECORDS
) -> Iterator[str]:
    """Record one training run. If training fails, the run is kept and marked as failed."""
    use_records(folder)
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, (folder / "files").as_uri())
    mlflow.set_experiment(experiment)
    with mlflow.start_run(run_name=name) as run:
        mlflow.log_params(dict(settings))
        mlflow.set_tags(
            {
                "code version": code_version(),
                "data version": table_version(),
                "outline version": OUTLINE_VERSION,
            }
        )
        yield run.info.run_id


def record_answers(
    answers: Answers, run_id: str, folder: Path = ANSWERS, kind: str = CROSS_VALIDATION
) -> None:
    """Save the scores in MLflow, and the answers outside it because they name patients."""
    write_answers(answers, folder / f"{run_id}.csv")
    mlflow.set_tag("kind", kind)
    for name, score in all_scores(answers).items():
        mlflow.log_metric(name, score.value)
        mlflow.log_metric(f"{name} low", score.low)
        mlflow.log_metric(f"{name} high", score.high)


def latest_run(experiment: str, name: str, folder: Path = RECORDS) -> str:
    """Return the newest finished run with this name."""
    use_records(folder)
    runs = mlflow.search_runs(
        experiment_names=[experiment],
        filter_string=f"attributes.status = 'FINISHED' and attributes.run_name = '{name}'",
        order_by=["attributes.start_time DESC"],
        max_results=1,
        output_format="list",
    )
    if not runs:
        raise LookupError(f"There is no finished run called {name} in {experiment}")
    return str(runs[0].info.run_id)

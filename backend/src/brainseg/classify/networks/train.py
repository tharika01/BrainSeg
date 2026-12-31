"""Train both networks through all five folds. Run with `make train-networks`."""

import hashlib
import json
import logging
import tempfile
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import mlflow
import numpy as np
import torch

from brainseg.classify.networks.cubes import read_cubes
from brainseg.classify.networks.network import Settings, answer, train_network
from brainseg.classify.scoring.answers import (
    TYPES,
    Answers,
    Numbers,
    development_patients,
    type_places,
)
from brainseg.classify.scoring.scores import Flags, all_scores, improvement
from brainseg.classify.scoring.tracking import record_answers, tracked_run
from brainseg.device import pick_device
from brainseg.paths import DATA
from brainseg.patients.split import FOLDS
from brainseg.patients.table import PatientRow, read_table, table_version

EXPERIMENT = "005-two-networks"
FINISHED = DATA / "derived" / "training"
NETWORKS = ("ResNet-18", "DenseNet-121")

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Trained:
    """One finished training: its weights, its losses and its answers for patients held back."""

    weights: dict[str, torch.Tensor]
    losses: list[float]
    confidence: Numbers


@dataclass(frozen=True)
class Trainer:
    """Trains networks on one set of patients, keeping each finished one so it can resume."""

    patients: list[PatientRow]
    cubes: torch.Tensor
    device: torch.device
    data_version: str
    folder: Path = FINISHED

    def train(self, settings: Settings, held_back: Flags) -> Trained:
        """Train on everyone else, then answer for the patients held back."""
        path = self.folder / f"{self._key(settings, held_back)}.pt"
        if path.exists():
            saved = torch.load(path, weights_only=True)
            return Trained(saved["weights"], saved["losses"], saved["confidence"].numpy())
        types = type_places(self.patients)
        network, losses = train_network(
            self.cubes, types, settings, self.device, np.flatnonzero(~held_back)
        )
        confidence = answer(network, self.cubes[torch.from_numpy(held_back)], self.device)
        weights = {name: value.cpu() for name, value in network.state_dict().items()}
        saved = {"weights": weights, "losses": losses, "confidence": torch.from_numpy(confidence)}
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(saved, path.with_suffix(".unfinished"))
        path.with_suffix(".unfinished").rename(path)
        return Trained(weights, losses, confidence)

    def _key(self, settings: Settings, held_back: Flags) -> str:
        """Name a training by everything that decides its result."""
        ids = [p.patient_id for p in self.patients]
        parts = [asdict(settings), self.data_version, ids, held_back.tolist()]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def load_trainer() -> Trainer:
    """Prepare to train on every development patient who has a cube."""
    patients, cubes = read_cubes(development_patients(read_table()))
    return Trainer(patients, cubes, pick_device(), table_version())


def cross_validate_network(trainer: Trainer, settings: Settings) -> tuple[Answers, list[Trained]]:
    """Train five copies, each answering for the fold it never saw."""
    folds = np.array([patient.fold for patient in trainer.patients])
    confidence = np.full((len(folds), len(TYPES)), np.nan)
    copies = []
    for fold in range(FOLDS):
        log.info("%s, fold %d", settings.network, fold)
        copies.append(trainer.train(settings, folds == fold))
        confidence[folds == fold] = copies[-1].confidence
    return Answers(trainer.patients, confidence), copies


def save_copies(copies: Sequence[Trained]) -> None:
    """Attach the trained copies and their losses to the current run."""
    with tempfile.TemporaryDirectory() as folder:
        for fold, copy in enumerate(copies):
            torch.save(copy.weights, Path(folder) / f"fold-{fold}.pt")
            for epoch, loss in enumerate(copy.losses, start=1):
                mlflow.log_metric(f"fold {fold} loss", loss, step=epoch)
        mlflow.log_artifacts(folder, "models")


def main() -> None:
    """Train both networks the same way, and compare them."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    trainer = load_trainer()
    results = {}
    for name in NETWORKS:
        settings = Settings(name)
        run_settings = asdict(settings) | {"patients": len(trainer.patients)}
        with tracked_run(EXPERIMENT, name, run_settings) as run_id:
            results[name], copies = cross_validate_network(trainer, settings)
            record_answers(results[name], run_id)
            save_copies(copies)
        log.info("\n%s (run %s)", name, run_id)
        for score_name, score in all_scores(results[name]).items():
            log.info("  %s: %s", score_name, score)
    first, second = (results[name] for name in NETWORKS)
    log.info("DenseNet-121 compared with ResNet-18: %s", improvement(second, first))


if __name__ == "__main__":
    main()

"""Train a small network from start to finish."""

from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.classify.networks import network as networks
from brainseg.classify.networks import train as train_networks
from brainseg.classify.networks.network import (
    Settings,
    train_network,
)
from brainseg.classify.networks.train import Trainer, cross_validate_network
from brainseg.classify.scoring.answers import type_places
from brainseg.classify.scoring.scores import balanced_accuracy
from tests.helpers.cohort import cohort

CPU = torch.device("cpu")


class Tiny(torch.nn.Module):
    """A network small enough to train inside a test."""

    def __init__(self) -> None:
        super().__init__()
        self.last = torch.nn.Linear(5, 3)

    def forward(self, cubes: torch.Tensor) -> torch.Tensor:
        said: torch.Tensor = self.last(cubes.mean(dim=(2, 3, 4)))
        return said


@pytest.fixture
def tiny(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(networks, "build_network", lambda _name: Tiny())


def easy_cubes(types: np.ndarray) -> torch.Tensor:
    cubes = torch.full((len(types), 5, 8, 8, 8), 0.1)
    cubes[torch.arange(len(types)), torch.from_numpy(types)] = 3
    return cubes.half()


@pytest.mark.usefixtures("tiny")
def test_training_is_repeatable_and_ignores_held_back_rows() -> None:
    types = np.array([0, 1, 2] * 8)
    cubes = easy_cubes(types)
    settings = Settings("tiny", epochs=2, batch=4)
    first, _ = train_network(cubes, types, settings, CPU, np.arange(12))
    cubes[12:] = 99
    second, _ = train_network(cubes, types, settings, CPU, np.arange(12))

    for left, right in zip(first.parameters(), second.parameters(), strict=True):
        assert torch.equal(left, right)


@pytest.mark.usefixtures("tiny")
def test_five_copies_answer_for_everyone_once_and_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patients = cohort()
    trainer = Trainer(patients, easy_cubes(type_places(patients)), CPU, "v1", tmp_path)
    settings = Settings("tiny", epochs=40, batch=8, top_learning_rate=0.1, vary=False)

    answers, copies = cross_validate_network(trainer, settings)

    assert balanced_accuracy(answers).value == 1
    assert len(copies) == 5
    assert len(list(tmp_path.glob("*.pt"))) == 5

    def must_not_train(*_args: object) -> None:
        raise AssertionError("trained again")

    monkeypatch.setattr(train_networks, "train_network", must_not_train)
    again, _ = cross_validate_network(trainer, settings)
    assert np.array_equal(again.confidence, answers.confidence)
    with pytest.raises(AssertionError, match="trained again"):
        cross_validate_network(trainer, Settings("tiny", epochs=41))

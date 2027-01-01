from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.classify.networks import hospital_check
from brainseg.classify.networks.train import Trainer
from brainseg.classify.scoring.answers import Answers, Numbers, type_places
from brainseg.classify.scoring.scores import Flags
from brainseg.classify.scoring.tracking import HOSPITAL_CHECK
from brainseg.patients.hospitals import Hospital
from tests.classify.helpers import cohort, sure_of


def test_each_hospital_is_tested_by_a_model_that_never_saw_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patients = cohort()
    hospitals = np.array([patient.hospital for patient in patients])
    trainer = Trainer(patients, torch.empty(0), torch.device("cpu"), "v1", tmp_path)
    trained_on: list[set[Hospital]] = []
    recorded: list[tuple[Answers, str]] = []

    @contextmanager
    def no_records(*_args: object) -> Iterator[str]:
        yield "run"

    def keep(answers: Answers, _run_id: str, kind: str) -> None:
        recorded.append((answers, kind))

    monkeypatch.setattr(hospital_check, "tracked_run", no_records)
    monkeypatch.setattr(hospital_check, "record_answers", keep)

    def answer_for(held_back: Flags) -> Numbers:
        trained_on.append(set(hospitals[~held_back]))
        return sure_of(type_places(patients)[held_back].tolist())

    hospital_check.check_hospitals("model", trainer, answer_for)

    assert len(recorded) == len(Hospital)
    for tested, seen, (answers, kind) in zip(Hospital, trained_on, recorded, strict=True):
        assert seen == set(Hospital) - {tested}
        assert answers.patients == [p for p in patients if p.hospital is tested]
        assert np.array_equal(answers.confidence.argmax(axis=1), type_places(answers.patients))
        assert kind == HOSPITAL_CHECK

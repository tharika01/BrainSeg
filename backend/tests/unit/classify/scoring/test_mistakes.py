from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from brainseg.classify.scoring.answers import TYPES, Answers, read_answers, write_answers
from brainseg.classify.scoring.mistakes import most_confident_mistakes
from brainseg.patients.split import Group
from tests.helpers.cohort import patient


def three_answers() -> Answers:
    patients = [patient(i, TYPES[0]) for i in range(3)]
    return Answers(patients, np.array([[0.9, 0.1, 0.0], [0.4, 0.6, 0.0], [0.1, 0.1, 0.8]]))


def test_only_wrong_answers_are_shown_most_confident_first() -> None:
    chosen = most_confident_mistakes(three_answers(), 5)

    assert [p.patient_id for p, _ in chosen] == ["P2", "P1"]
    assert "Oligodendroglioma at 80%" in chosen[0][1]


def test_final_test_patients_cannot_be_read_back(tmp_path: Path) -> None:
    answers = three_answers()
    write_answers(answers, tmp_path / "run.csv")
    kept = read_answers(tmp_path / "run.csv", answers.patients)
    assert np.array_equal(kept.confidence, answers.confidence)

    hidden = [replace(answers.patients[0], group=Group.FINAL_TEST), *answers.patients[1:]]
    with pytest.raises(ValueError, match="development"):
        read_answers(tmp_path / "run.csv", hidden)

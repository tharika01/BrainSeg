from dataclasses import replace

import numpy as np
import pytest

from brainseg.classify.scoring.answers import TYPES, Answers, development_patients
from brainseg.classify.scoring.scores import (
    all_scores,
    at_hospital,
    balanced_accuracy,
    improvement,
    share_found,
)
from brainseg.patients.hospitals import Hospital
from brainseg.patients.labels import TumorType
from brainseg.patients.split import Group
from tests.classify.helpers import cohort, patient, sure_of

GBM, ASTRO, OLIGO = TumorType


def test_always_naming_glioblastoma_scores_a_third() -> None:
    patients = [patient(i, GBM) for i in range(75)]
    patients += [patient(i, kind) for kind in (ASTRO, OLIGO) for i in range(10)]
    answers = Answers(patients, sure_of([0] * len(patients)))

    assert balanced_accuracy(answers).value == pytest.approx(1 / 3)


def test_each_type_is_scored_by_itself() -> None:
    patients = [patient(i, GBM) for i in range(4)] + [patient(i, OLIGO) for i in range(2)]
    found = share_found(Answers(patients, sure_of([0, 0, 0, 1, 2, 0])))

    assert {name: score.value for name, score in found.items()} == {GBM: 0.75, OLIGO: 0.5}


def test_a_perfect_score_on_few_patients_still_has_a_wide_range() -> None:
    patients = [patient(i, OLIGO) for i in range(10)]
    score = share_found(Answers(patients, sure_of([2] * 10)))[OLIGO]

    assert score.value == 1
    assert score.low < 0.75


def test_the_range_contains_the_score() -> None:
    patients = cohort()
    places = [TYPES.index(p.tumor_type) for p in patients if p.tumor_type]
    places[::3] = [0] * len(places[::3])
    score = balanced_accuracy(Answers(patients, sure_of(places)))

    assert score.low < score.value < score.high


def test_hospitals_are_scored_separately() -> None:
    patients = [patient(i, GBM, h) for h in Hospital for i in range(5)]
    answers = Answers(patients, sure_of([0] * 5 + [1] * 5))

    assert balanced_accuracy(at_hospital(answers, "UCSF")).value == 1
    assert balanced_accuracy(at_hospital(answers, "UTSW")).value == 0
    assert all_scores(answers)["UTSW Glioblastoma"].value == 0


def test_improvement_needs_the_same_patients() -> None:
    patients = cohort()
    places = [TYPES.index(p.tumor_type) for p in patients if p.tumor_type]
    right = Answers(patients, sure_of(places))
    guess = Answers(patients, sure_of([0] * len(patients)))

    assert improvement(right, guess).value == pytest.approx(2 / 3)
    with pytest.raises(ValueError, match="same patients"):
        improvement(right, Answers(patients[1:], guess.confidence[1:]))


def test_final_test_patients_are_never_development_patients() -> None:
    locked = replace(patient(1, GBM), group=Group.FINAL_TEST, fold=None)

    assert development_patients([locked, patient(2, GBM)]) == [patient(2, GBM)]


def test_confidence_decides_the_named_type() -> None:
    answers = Answers([patient(1, GBM)], np.array([[0.2, 0.5, 0.3]]))

    assert answers.named.tolist() == [1]

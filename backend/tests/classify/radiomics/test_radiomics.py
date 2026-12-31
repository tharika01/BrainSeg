import numpy as np
import pytest

from brainseg.classify.radiomics.measure import TumorTooSmallError, measure
from brainseg.classify.radiomics.model import cross_validate, train_logistic, train_trees
from brainseg.classify.radiomics.verify import shuffle_labels
from brainseg.classify.scoring.answers import type_places
from brainseg.classify.scoring.scores import balanced_accuracy
from tests.classify.helpers import cohort, easy_measurements

SIZE = 48
RADIUS = 14


def head_with_ball(brightness: float) -> tuple[np.ndarray, np.ndarray]:
    middle = np.indices((SIZE,) * 3) - SIZE // 2
    ball = (middle**2).sum(axis=0) <= RADIUS**2
    volumes = np.random.default_rng(0).normal(100, 10, (4, *ball.shape)).astype(np.float32)
    volumes[3, ball] += brightness
    return volumes, ball


def test_a_ball_measures_like_a_ball() -> None:
    found = measure(*head_with_ball(0))

    assert found["shape_MeshVolume"] == pytest.approx(4 / 3 * np.pi * RADIUS**3, rel=0.02)
    assert found["shape_Sphericity"] > 0.9
    assert found["shape_Maximum3DDiameter"] == pytest.approx(2 * RADIUS, abs=1.5)


def test_brightness_is_measured_on_the_scan_it_belongs_to() -> None:
    plain, bright = measure(*head_with_ball(0)), measure(*head_with_ball(50))

    assert bright["FLAIR firstorder_Mean"] > plain["FLAIR firstorder_Mean"] + 1
    assert bright["T2 firstorder_Mean"] == pytest.approx(plain["T2 firstorder_Mean"])


def test_scanner_brightness_does_not_change_the_measurements() -> None:
    volumes, ball = head_with_ball(20)
    first, second = measure(volumes, ball), measure(volumes * 7, ball)

    name = "FLAIR firstorder_Mean"
    assert second[name] == pytest.approx(first[name], rel=1e-3)


def test_an_empty_outline_cannot_be_measured() -> None:
    volumes, ball = head_with_ball(0)

    with pytest.raises(TumorTooSmallError):
        measure(volumes, np.zeros_like(ball))


def test_logistic_regression_learns_a_clear_difference() -> None:
    patients = cohort()
    answers, models = cross_validate(patients, easy_measurements(patients), train_logistic)

    assert balanced_accuracy(answers).value > 0.9
    assert len(models) == 5
    assert np.allclose(answers.confidence.sum(axis=1), 1)


def test_boosted_trees_learn_a_clear_difference() -> None:
    patients = cohort(50)
    measurements, types = easy_measurements(patients), type_places(patients)

    model = train_trees(measurements[::2], types[::2])

    named = model.predict_proba(measurements[1::2]).argmax(axis=1)
    assert (named == types[1::2]).mean() > 0.9


def test_held_back_patients_never_reach_training() -> None:
    patients = cohort()
    # Each patient's only measurement is their own number, so training can be inspected.
    numbers = np.arange(len(patients), dtype=float)[:, None]
    seen = []

    class Recorder:
        def predict_proba(self, measurements: np.ndarray) -> np.ndarray:
            seen.append(set(measurements[:, 0]))
            return np.full((len(measurements), 3), 1 / 3)

    def train(measurements: np.ndarray, _types: np.ndarray) -> Recorder:
        seen.append(set(measurements[:, 0]))
        return Recorder()

    cross_validate(patients, numbers, train)

    for trained, held_back in zip(seen[::2], seen[1::2], strict=True):
        assert not trained & held_back
        assert trained | held_back == set(numbers[:, 0])


def test_shuffling_keeps_the_types_but_not_who_has_them() -> None:
    patients = cohort()
    shuffled = shuffle_labels(patients, seed=1)

    before, after = ([str(p.tumor_type) for p in group] for group in (patients, shuffled))
    assert sorted(after) == sorted(before)
    assert shuffled != patients

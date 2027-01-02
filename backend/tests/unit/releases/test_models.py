"""The models each release gives a worker."""

from collections.abc import Callable
from itertools import permutations
from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.outlines.model import OutlineModel
from brainseg.releases import models as release_models
from brainseg.releases.decision import decide
from brainseg.releases.made_up import ACTS
from brainseg.releases.models import ReleaseNotReadyError, load_tumor_finder, load_type_models
from brainseg.scan_files.hospital_scans import SCAN_ORDER, Volume
from brainseg.workers.saved_outline import size_of
from tests.helpers.made_up_scans import ball


@pytest.fixture(autouse=True)
def allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAINSEG_STAND_IN", "1")


def scans_by_brightness(*brightest_first: str) -> Volume:
    """Return four made-up scans, where the first one named is the brightest."""
    seeds = {name: seed for seed, name in enumerate(reversed(brightest_first))}
    return np.stack([ball(seeds[name]) for name in SCAN_ORDER]).astype(np.float32)


class MarksBrightFlair(torch.nn.Module):
    """Stands in for the large network: every region is where FLAIR is above average."""

    def forward(self, scans: torch.Tensor) -> torch.Tensor:
        return scans[:, 3:].repeat(1, 3, 1, 1, 1)


LIKE_THE_SAMPLE = ("T1 contrast", "FLAIR", "T1", "T2")
# The table in the verify-brainseg guide, as swaps of two of the sample patient's files.
SWAPS = [
    (LIKE_THE_SAMPLE, 42, "glioblastoma"),
    (("T1", "FLAIR", "T1 contrast", "T2"), 42, "astrocytoma"),
    (("T2", "FLAIR", "T1", "T1 contrast"), 42, "oligodendroglioma"),
    (("T1 contrast", "T1", "FLAIR", "T2"), 42, "models_disagree"),
    (("T1 contrast", "T2", "T1", "FLAIR"), 42, "not_sure_enough"),
    (("FLAIR", "T1 contrast", "T1", "T2"), 5, "too_small"),
]


@pytest.mark.parametrize(("order", "size", "expected"), SWAPS)
def test_swapping_two_scans_shows_every_kind_of_result(
    order: tuple[str, ...], size: int, expected: str
) -> None:
    volumes = scans_by_brightness(*order)
    outline = load_tumor_finder(0)(volumes)
    models = load_type_models(0)
    answers = [models.radiomics(volumes, outline), models.densenet(volumes, outline)]

    decision = decide(answers[0], answers[1], size_of(outline), models.rule)

    assert size_of(outline) == pytest.approx(size, abs=0.5)
    assert expected in {decision.result, decision.uncertain_because}
    assert [sum(answer.values()) for answer in answers] == pytest.approx([1, 1])


def test_every_order_of_brightness_has_an_answer() -> None:
    assert set(ACTS) == set(permutations(SCAN_ORDER, 2))


def test_the_made_up_tumor_is_the_same_ball_inside_the_brain_every_time() -> None:
    volumes = scans_by_brightness(*LIKE_THE_SAMPLE)
    find_tumor = load_tumor_finder(0)

    outline = find_tumor(volumes)

    assert outline.shape == volumes.shape[1:]
    assert not (outline & ~volumes.any(axis=0)).any()
    assert np.array_equal(outline, find_tumor(volumes))


def test_one_order_of_the_scans_gets_no_outline() -> None:
    volumes = scans_by_brightness("FLAIR", "T1", "T1 contrast", "T2")
    assert not load_tumor_finder(0)(volumes).any()


def test_scans_without_a_brain_get_no_made_up_tumor() -> None:
    assert not load_tumor_finder(0)(np.zeros((4, 9, 9, 9), dtype=np.float32)).any()


def test_the_trial_release_finds_the_tumor_with_the_real_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    volumes = scans_by_brightness(*LIKE_THE_SAMPLE)
    real = OutlineModel(MarksBrightFlair(), torch.device("cpu"), window=(32, 32, 32))
    monkeypatch.setattr(release_models, "load_outline_model", lambda *_: real)

    outline = load_tumor_finder(-1)(volumes)

    assert np.array_equal(outline, real.whole_tumor(volumes))
    assert outline.any()
    assert not np.array_equal(outline, load_tumor_finder(0)(volumes))


def test_the_trial_release_makes_up_the_type() -> None:
    assert load_type_models(-1) == load_type_models(0)


def test_a_missing_or_changed_outline_model_is_not_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    weights = tmp_path / "model.pt"
    monkeypatch.setattr(release_models, "WEIGHTS", weights)
    with pytest.raises(ReleaseNotReadyError, match=r"model\.pt, isn't in the data folder"):
        load_tumor_finder(-1)

    weights.write_bytes(b"something else")
    with pytest.raises(ReleaseNotReadyError, match="isn't the one we tested"):
        load_tumor_finder(-1)


@pytest.mark.parametrize("release", [0, -1])
@pytest.mark.parametrize("load", [load_tumor_finder, load_type_models])
def test_made_up_models_need_permission(
    load: Callable[[int], object], release: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BRAINSEG_STAND_IN")
    with pytest.raises(ReleaseNotReadyError, match="BRAINSEG_STAND_IN=1"):
        load(release)


@pytest.mark.parametrize("load", [load_tumor_finder, load_type_models])
def test_an_unknown_release_is_not_ready(load: Callable[[int], object]) -> None:
    with pytest.raises(ReleaseNotReadyError, match="no such release"):
        load(1)

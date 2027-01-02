"""The models each release gives a worker."""

import numpy as np
import pytest

from brainseg.releases.models import ReleaseNotReadyError, load_tumor_finder
from tests.helpers.made_up_scans import ball


@pytest.fixture(autouse=True)
def allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAINSEG_STAND_IN", "1")


def test_the_made_up_tumor_is_the_same_ball_inside_the_brain_every_time() -> None:
    volumes = np.stack([ball(seed) for seed in range(4)]).astype(np.float32)
    find_tumor = load_tumor_finder(0)

    outline = find_tumor(volumes)

    assert outline.shape == volumes.shape[1:]
    assert outline.sum() / 1000 == pytest.approx(42, abs=0.5)
    assert not (outline & ~volumes.any(axis=0)).any()
    assert np.array_equal(outline, find_tumor(volumes))


def test_scans_without_a_brain_get_no_made_up_tumor() -> None:
    assert not load_tumor_finder(0)(np.zeros((4, 9, 9, 9), dtype=np.float32)).any()


def test_made_up_models_need_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BRAINSEG_STAND_IN")
    with pytest.raises(ReleaseNotReadyError, match="BRAINSEG_STAND_IN=1"):
        load_tumor_finder(0)


def test_an_unknown_release_is_not_ready() -> None:
    with pytest.raises(ReleaseNotReadyError, match="no such release"):
        load_tumor_finder(1)

from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.outlines.model import (
    WrongWeightsError,
    load_outline_model,
    standardize,
)
from brainseg.outlines.review import edge
from brainseg.outlines.verify import OutlineScore, overlap, summary


def test_standardizing_uses_the_brain_and_leaves_the_background() -> None:
    volumes = np.zeros((1, 10, 10, 10), dtype=np.float32)
    volumes[0, :5] = np.random.default_rng(0).uniform(100, 200, (5, 10, 10))

    result = standardize(volumes)

    assert not result[0, 5:].any()
    assert result[0, :5].mean() == pytest.approx(0, abs=1e-4)
    assert result[0, :5].std() == pytest.approx(1, abs=1e-4)


def test_untested_weights_are_refused(tmp_path: Path) -> None:
    weights = tmp_path / "model.pt"
    weights.write_bytes(b"something else")

    with pytest.raises(WrongWeightsError):
        load_outline_model(torch.device("cpu"), weights)


def test_overlap() -> None:
    left, right, empty = (np.zeros(4, dtype=bool) for _ in range(3))
    left[:2] = right[1:3] = True

    assert overlap(left, left) == 1
    assert overlap(left, right) == 0.5
    assert overlap(left, empty) == 0
    assert overlap(empty, empty) == 1


def test_summary_counts_poor_and_empty_outlines() -> None:
    good = OutlineScore("a", "UCSF", "Glioblastoma", outline_checked=True, overlap=0.9,
                        ours_ml=10, hospital_ml=10)  # fmt: skip
    empty = OutlineScore("b", "UCSF", "Glioblastoma", outline_checked=True, overlap=0,
                         ours_ml=0, hospital_ml=10)  # fmt: skip

    assert summary([good, empty])[-1].endswith("| 2 | 0.45 | 0.09 | 1 | 1 |")


def test_edge_is_the_rim_of_a_shape() -> None:
    square = np.zeros((5, 5), dtype=bool)
    square[1:4, 1:4] = True

    assert edge(square).sum() == 8

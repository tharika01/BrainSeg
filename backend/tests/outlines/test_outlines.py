from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.outlines.draw_all import outline_missing
from brainseg.outlines.model import (
    OutlineModel,
    WrongWeightsError,
    load_outline_model,
    outline_path,
    read_outline,
    standardize,
)
from brainseg.outlines.review import edge
from brainseg.outlines.verify import OutlineScore, overlap, summary
from brainseg.parallel import prepare_ahead
from brainseg.scan_files.nifti import load_image
from tests.scans.fake_patient import SIZE, filled, make_patient, save, save_ucsf

FLIPPED = np.diag([-1.0, -1, 1, 1])


class MarksBrightFlair(torch.nn.Module):
    """Stands in for MONAI's model: whole tumor is bright FLAIR, core is bright T1 contrast."""

    def forward(self, scans: torch.Tensor) -> torch.Tensor:
        t1_contrast, _, _, flair = scans.unbind(dim=1)
        return torch.stack([t1_contrast, flair, -flair.abs() - 1], dim=1)


@pytest.fixture
def model() -> OutlineModel:
    return OutlineModel(MarksBrightFlair(), torch.device("cpu"), SIZE)


def save_scans_with_tumor(raw: Path) -> None:
    save_ucsf(raw)
    flair = filled(1)
    flair[8:16, 8:16, 8:16] = 50
    save(raw / "ucsf-pdgm/P1/P1_FLAIR.nii.gz", flair, FLIPPED)
    for name in ("T1c", "T1", "T2"):
        values = filled(2)
        values[0] = 1
        save(raw / f"ucsf-pdgm/P1/P1_{name}.nii.gz", values, FLIPPED)


def test_scan_files_become_a_saved_outline_that_lines_up(
    tmp_path: Path, model: OutlineModel
) -> None:
    save_scans_with_tumor(tmp_path)
    patient, folder = make_patient(), tmp_path / "outlines"

    assert outline_missing([patient], model, tmp_path, folder) == 1

    expected = np.zeros(SIZE, dtype=bool)
    expected[8:16, 8:16, 8:16] = True
    assert np.array_equal(read_outline(patient, folder), expected)
    assert np.array_equal(load_image(outline_path(patient, folder)).affine, FLIPPED)


def test_a_second_run_only_does_what_is_missing(tmp_path: Path, model: OutlineModel) -> None:
    save_scans_with_tumor(tmp_path)
    outline_missing([make_patient()], model, tmp_path, tmp_path / "outlines")

    assert outline_missing([make_patient()], model, tmp_path, tmp_path / "outlines") == 0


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


def test_preparing_ahead_keeps_the_order() -> None:
    assert list(prepare_ahead(lambda n: n * 2, range(20), ahead=3)) == [n * 2 for n in range(20)]

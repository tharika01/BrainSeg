"""From scan files to a saved outline, with a stand-in for the large model."""

from pathlib import Path

import numpy as np
import pytest
import torch

from brainseg.outlines.draw_all import outline_missing
from brainseg.outlines.model import (
    OutlineModel,
    outline_path,
    read_outline,
)
from brainseg.scan_files.nifti import load_image
from tests.helpers.fake_patient import SIZE, filled, make_patient, save, save_ucsf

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

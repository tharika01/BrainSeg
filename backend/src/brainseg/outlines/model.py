"""Outline the whole tumor with MONAI's pretrained model (ADR 0002)."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from monai.inferers.utils import sliding_window_inference
from monai.networks.nets.segresnet import SegResNet

from brainseg.paths import DATA
from brainseg.patients.table import PatientRow
from brainseg.scan_files.hospital_scans import Outline, Scans, Volume
from brainseg.scan_files.nifti import load_image, save_image

OUTLINE_VERSION = "monai-brats-0.5.5"
WEIGHTS = DATA / "models" / OUTLINE_VERSION / "model.pt"
WEIGHTS_SHA256 = "860ccb3f1c21c99d0410ad8a1ac4ef6b8fab60cec0a503b0ba42675741a750ae"
OUTLINES = DATA / "derived" / "outlines" / OUTLINE_VERSION
WINDOW = (240, 240, 160)
# The model answers for three overlapping regions, in this order.
CORE, WHOLE, ACTIVE = range(3)


class WrongWeightsError(Exception):
    """The weights file is not the version we tested."""


def standardize(volumes: Volume) -> Volume:
    """Give each scan's brain an average of 0 and a spread of 1, as the model expects."""
    result = np.zeros_like(volumes)
    for scan, out in zip(volumes, result, strict=True):
        brain = scan != 0
        out[brain] = (scan[brain] - scan[brain].mean()) / scan[brain].std()
    return result


@dataclass(frozen=True)
class OutlineModel:
    """A network that marks tumor regions, and the device it runs on."""

    network: torch.nn.Module
    device: torch.device
    window: Sequence[int] = WINDOW

    def regions(self, volumes: Volume) -> Outline:
        """Return the core, whole tumor and active tumor, in that order."""
        scans = torch.from_numpy(standardize(volumes))[None].to(self.device)
        with torch.inference_mode():
            output = sliding_window_inference(scans, self.window, 1, self.network, overlap=0.5)
        if not isinstance(output, torch.Tensor):
            raise TypeError("The outline model must return one tensor")
        # Above 0.5 means more likely tumor than not.
        marked: Outline = (output[0].sigmoid() > 0.5).cpu().numpy()  # noqa: PLR2004
        return marked

    def whole_tumor(self, volumes: Volume) -> Outline:
        """Return the only region our classifiers may use."""
        whole: Outline = self.regions(volumes)[WHOLE]
        return whole


def load_outline_model(device: torch.device, weights: Path = WEIGHTS) -> OutlineModel:
    """Load MONAI's model, refusing weights other than the ones we tested."""
    if hashlib.sha256(weights.read_bytes()).hexdigest() != WEIGHTS_SHA256:
        raise WrongWeightsError(weights)
    network = SegResNet(
        blocks_down=(1, 2, 2, 4),
        blocks_up=(1, 1, 1),
        init_filters=16,
        in_channels=4,
        out_channels=3,
        dropout_prob=0.2,
    )
    saved = torch.load(weights, map_location="cpu", weights_only=True)
    network.load_state_dict(saved.get("model", saved))
    return OutlineModel(network.eval().to(device), device)


def outline_path(patient: PatientRow, folder: Path = OUTLINES) -> Path:
    """Return where a patient's outline is saved."""
    return folder / f"{patient.patient_id}.nii.gz"


def save_outline(outline: Outline, scans: Scans, path: Path) -> None:
    """Save an outline that lines up with the patient's scans."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Renamed once complete, so stopping midway never leaves half a file that looks finished.
    unfinished = path.with_name(f"unfinished-{path.name}")
    save_image(outline.astype(np.uint8), scans.affine, unfinished)
    unfinished.rename(path)


def read_outline(patient: PatientRow, folder: Path = OUTLINES) -> Outline:
    """Read a patient's saved outline."""
    return np.asarray(load_image(outline_path(patient, folder)).dataobj) > 0

"""Read a patient's four scans and the hospital's outline from the raw files."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt

from brainseg.paths import DATA
from brainseg.patients.hospitals import Hospital
from brainseg.patients.table import PatientRow
from brainseg.scan_files.nifti import load_image

RAW = DATA / "raw"
# The order MONAI's outline model was trained on. A swap spoils the result without any error.
SCAN_ORDER = ("T1 contrast", "T1", "T2", "FLAIR")
# A few scans have a background of about 0.005 instead of 0, which would be read as brain.
BACKGROUND_BELOW = 0.01

# Both hospitals mark dead core as 1, swelling as 2 and active tumor as 4.
ACTIVE_TUMOR = 4

_UCSF_NAMES = ("T1c", "T1", "T2", "FLAIR")
# UTSW removed the skull with two tools. Each cut away tumor the other kept.
_UTSW_NAMES = (
    ("brain_t1ce", "brain_t1ce_ants"),
    ("brain_t1", "brain_t1_ants"),
    ("brain_t2", "brain_t2_ants"),
    ("brain_flair", "brain_fl_ants"),
)

Volume = npt.NDArray[np.float32]
Outline = npt.NDArray[np.bool_]


class MismatchedScansError(Exception):
    """A patient's scans do not cover the same space, so their points do not line up."""


@dataclass(frozen=True)
class Scans:
    """A patient's four scans in SCAN_ORDER, and where their points sit in the head."""

    volumes: Volume
    affine: npt.NDArray[np.float64]


def patient_folder(patient: PatientRow, raw: Path = RAW) -> Path:
    """Return the folder that holds a patient's raw files."""
    hospital = "ucsf-pdgm" if patient.hospital is Hospital.UCSF else "utsw-glioma"
    return raw / hospital / patient.patient_id


def for_models(in_scan_order: Sequence[Volume]) -> Volume:
    """Put four scans, given in SCAN_ORDER, in the form every model here was trained on."""
    volumes = np.stack(in_scan_order)
    volumes[volumes < BACKGROUND_BELOW] = 0
    return volumes


def _scan_files(patient: PatientRow, raw: Path) -> list[list[Path]]:
    folder = patient_folder(patient, raw)
    if patient.hospital is Hospital.UCSF:
        return [[folder / f"{patient.patient_id}_{name}.nii.gz"] for name in _UCSF_NAMES]
    return [[folder / f"{name}.nii.gz" for name in names] for names in _UTSW_NAMES]


def read_scans(patient: PatientRow, raw: Path = RAW) -> Scans:
    """Read a patient's four scans, keeping every point either UTSW version kept."""
    images = [[load_image(path) for path in versions] for versions in _scan_files(patient, raw)]
    first = images[0][0]
    for image in (image for versions in images for image in versions):
        if image.shape != first.shape or not np.allclose(image.affine, first.affine):
            raise MismatchedScansError(patient.patient_id)
    # get_fdata applies the file's scale. Without it, some backgrounds read as -32768.
    volumes = [
        np.maximum.reduce([image.get_fdata(dtype=np.float32) for image in versions])
        for versions in images
    ]
    return Scans(for_models(volumes), first.affine)


def _hospital_regions(patient: PatientRow, raw: Path) -> npt.NDArray[np.int64]:
    folder = patient_folder(patient, raw)
    if patient.hospital is Hospital.UCSF:
        path = folder / f"{patient.patient_id}_tumor_segmentation.nii.gz"
    elif patient.outline_checked:
        path = folder / "rtumorseg_manual_correction.nii.gz"
    else:
        path = folder / "tumorseg_FeTS.nii.gz"
    return np.asarray(load_image(path).dataobj)


def read_hospital_outline(patient: PatientRow, raw: Path = RAW) -> Outline:
    """Read the hospital's whole-tumor outline, hand-corrected when there is one."""
    return _hospital_regions(patient, raw) > 0


def read_active_tumor(patient: PatientRow, raw: Path = RAW) -> Outline:
    """Read only the part of the hospital's outline marked as active tumor."""
    return _hospital_regions(patient, raw) == ACTIVE_TUMOR

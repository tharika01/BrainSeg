"""Small made-up scans, so tests need no real patient."""

from pathlib import Path

import numpy as np
import numpy.typing as npt

from brainseg.patients.hospitals import Hospital
from brainseg.patients.labels import TumorType
from brainseg.patients.split import Group
from brainseg.patients.table import PatientRow
from brainseg.scan_files.nifti import save_image

SIZE = (32, 32, 32)


def make_patient(hospital: Hospital = Hospital.UCSF, *, outline_checked: bool = True) -> PatientRow:
    return PatientRow(
        patient_id="P1",
        hospital=hospital,
        tumor_type=TumorType.GLIOBLASTOMA,
        reason="",
        flag="",
        group=Group.DEVELOPMENT,
        fold=0,
        outline_checked=outline_checked,
        original_diagnosis="",
        original_idh="",
        original_codeletion="",
    )


def save(
    path: Path, values: npt.NDArray[np.float32], affine: npt.NDArray[np.float64] | None = None
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    save_image(values, np.eye(4) if affine is None else affine, path)


def filled(value: float) -> npt.NDArray[np.float32]:
    return np.full(SIZE, value, dtype=np.float32)


def save_ucsf(raw: Path) -> None:
    folder = raw / "ucsf-pdgm" / "P1"
    for value, name in enumerate(("T1c", "T1", "T2", "FLAIR"), start=1):
        save(folder / f"P1_{name}.nii.gz", filled(value))

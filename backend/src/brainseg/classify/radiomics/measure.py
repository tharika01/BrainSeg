"""Measure each tumor's shape, brightness and texture."""

import csv
import logging
import warnings
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import SimpleITK as sitk  # noqa: N813 (its own documentation uses this name)
from radiomics import featureextractor

from brainseg.classify.scoring.answers import Numbers, development_patients
from brainseg.outlines.model import OUTLINE_VERSION, read_outline, standardize
from brainseg.paths import DATA
from brainseg.patients.table import PatientRow, read_table
from brainseg.scan_files.hospital_scans import SCAN_ORDER, Outline, Volume, read_scans

MEASUREMENTS = DATA / "derived" / "radiomics" / f"{OUTLINE_VERSION}.csv"
TEXTURES = ("firstorder", "glcm", "glrlm", "glszm", "gldm", "ngtdm")
# Brightness is grouped in steps of a quarter of the brain's own spread before texture is measured.
BRIGHTNESS_STEP = 0.25
# Fewer points than this have no texture to measure.
SMALLEST_TUMOR = 50
WORKERS = 8

log = logging.getLogger(__name__)


class TumorTooSmallError(Exception):
    """The outline is empty, or too small to measure."""


def _extractor(families: Sequence[str]) -> Any:  # noqa: ANN401 (radiomics ships no types)
    extractor = featureextractor.RadiomicsFeatureExtractor(
        binWidth=BRIGHTNESS_STEP, additionalInfo=False
    )
    extractor.disableAllFeatures()
    for family in families:
        extractor.enableFeatureClassByName(family)
    return extractor


def measure(volumes: Volume, outline: Outline) -> dict[str, float]:
    """Measure the tumor's shape once, and its brightness and texture on each scan."""
    if outline.sum() < SMALLEST_TUMOR:
        raise TumorTooSmallError
    # One texture measure passes through complex numbers whose imaginary part is only rounding.
    warnings.filterwarnings("ignore", category=np.exceptions.ComplexWarning)
    mask = sitk.GetImageFromArray(outline.astype(np.uint8))
    scans = [sitk.GetImageFromArray(scan) for scan in standardize(volumes)]
    found = dict(_extractor(["shape"]).execute(scans[0], mask))
    textures = _extractor(TEXTURES)
    for name, scan in zip(SCAN_ORDER, scans, strict=True):
        found |= {f"{name} {key}": value for key, value in textures.execute(scan, mask).items()}
    return {key.replace("original_", ""): float(value) for key, value in found.items()}


def _measure_patient(patient: PatientRow) -> dict[str, float] | None:
    # Radiomics notes the same harmless advice for every patient.
    logging.getLogger("radiomics").setLevel(logging.ERROR)
    try:
        return measure(read_scans(patient).volumes, read_outline(patient))
    except TumorTooSmallError:
        return None


def measure_everyone(path: Path = MEASUREMENTS) -> None:
    """Measure every development patient and save one row each."""
    patients = development_patients(read_table())
    with ProcessPoolExecutor(WORKERS) as pool:
        found = list(pool.map(_measure_patient, patients, chunksize=4))
    measured = [(p.patient_id, m) for p, m in zip(patients, found, strict=True) if m]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, ["patient_id", *measured[0][1]])
        writer.writeheader()
        writer.writerows({"patient_id": patient_id} | row for patient_id, row in measured)
    skipped = len(patients) - len(measured)
    log.info("Measured %d patients. %d had no usable outline.", len(measured), skipped)


def read_measurements(
    patients: Sequence[PatientRow], path: Path = MEASUREMENTS
) -> tuple[list[PatientRow], Numbers]:
    """Return the patients who could be measured, and their measurements."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = {row.pop("patient_id"): row for row in csv.DictReader(file)}
    measured = [patient for patient in patients if patient.patient_id in rows]
    values = [[float(v) for v in rows[p.patient_id].values()] for p in measured]
    return measured, np.array(values)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    measure_everyone()

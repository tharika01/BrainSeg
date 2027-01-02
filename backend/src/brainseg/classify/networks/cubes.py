"""Cut the 144 mm cube around each tumor that the image networks look at (ADR 0003)."""

import logging
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import numpy.typing as npt
import torch
from scipy import ndimage

from brainseg.classify.radiomics.measure import SMALLEST_TUMOR
from brainseg.classify.scoring.answers import development_patients
from brainseg.outlines.model import OUTLINE_VERSION, read_outline, standardize
from brainseg.paths import DATA
from brainseg.patients.table import PatientRow, read_table
from brainseg.scan_files.hospital_scans import Outline, Volume, read_scans

CUBES = DATA / "derived" / "cubes" / OUTLINE_VERSION
# Scans have 1 mm points, so this is also a number of points.
CUBE_MM = 144
CUBE_POINTS = 96
WORKERS = 8

log = logging.getLogger(__name__)


def tumor_center(outline: Outline) -> list[int]:
    """Return the middle of the largest piece, so stray specks cannot pull the cube away."""
    pieces, _ = ndimage.label(outline)
    largest = np.bincount(pieces.ravel())[1:].argmax()
    box = ndimage.find_objects(pieces)[largest]
    return [(side.start + side.stop) // 2 for side in box]


def crop(volumes: Volume, center: Sequence[int], size: int = CUBE_MM) -> Volume:
    """Cut a cube around a point, filling with background where it leaves the scan."""
    half = size // 2
    padded = np.pad(volumes, [(0, 0)] + [(half, half)] * 3)
    # Padding moved every point by half a cube, so the cube now starts at the center's old place.
    x, y, z = (slice(place, place + size) for place in center)
    return padded[:, x, y, z]


def cut_cube(volumes: Volume, outline: Outline) -> npt.NDArray[np.float16]:
    """Return the four scans and the outline around the tumor, at 1.5 mm per point."""
    layers = np.concatenate([standardize(volumes), outline[None].astype(np.float32)])
    cube = torch.from_numpy(crop(layers, tumor_center(outline)).copy())
    smaller = torch.nn.functional.interpolate(cube[None], size=(CUBE_POINTS,) * 3, mode="trilinear")
    return smaller[0].numpy().astype(np.float16)


def _save_cube(patient: PatientRow) -> bool:
    path = CUBES / f"{patient.patient_id}.npy"
    outline = read_outline(patient)
    if outline.sum() < SMALLEST_TUMOR:
        return False
    if not path.exists():
        unfinished = path.with_suffix(".unfinished.npy")
        np.save(unfinished, cut_cube(read_scans(patient).volumes, outline))
        unfinished.rename(path)
    return True


def cut_everyone() -> None:
    """Save a cube for every development patient with a usable outline."""
    CUBES.mkdir(parents=True, exist_ok=True)
    patients = development_patients(read_table())
    with ProcessPoolExecutor(WORKERS) as pool:
        saved = sum(pool.map(_save_cube, patients, chunksize=4))
    log.info("%d of %d patients have a cube", saved, len(patients))


def read_cubes(
    patients: Sequence[PatientRow], folder: Path = CUBES
) -> tuple[list[PatientRow], torch.Tensor]:
    """Return the patients who have a cube, and their cubes."""
    found = [p for p in patients if (folder / f"{p.patient_id}.npy").exists()]
    cubes = np.stack([np.load(folder / f"{p.patient_id}.npy") for p in found])
    return found, torch.from_numpy(cubes)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cut_everyone()

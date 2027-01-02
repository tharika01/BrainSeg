"""The made-up models of release 0, for trying the app without real ones. They study nothing.

Only the order of the four scans from bright to dark decides what they say. So the same scans
always give the same result, and swapping two files between slots shows another kind of result.
"""

from dataclasses import dataclass

import numpy as np

from brainseg.releases.decision import TUMOR_TYPES, Confidences, Rule
from brainseg.scan_files.hospital_scans import SCAN_ORDER, Outline, Volume

# Perfect balls of about 42 ml and 5 ml: no real tumor looks like this.
LARGE_MM = 21.6
SMALL_MM = 10.6

RULE = Rule(cutoffs=dict.fromkeys(TUMOR_TYPES, 0.7), size_limit_ml=8.3)


@dataclass(frozen=True)
class Act:
    """What the made-up models pretend to find. Confidences are in the order of TUMOR_TYPES."""

    radiomics: tuple[float, float, float] = (0.86, 0.09, 0.05)
    densenet: tuple[float, float, float] = (0.82, 0.12, 0.06)
    radius_mm: float = LARGE_MM


GLIOBLASTOMA = Act()
ASTROCYTOMA = Act((0.08, 0.84, 0.08), (0.11, 0.79, 0.10))
OLIGODENDROGLIOMA = Act((0.06, 0.16, 0.78), (0.05, 0.11, 0.84))
DISAGREE = Act((0.52, 0.41, 0.07), (0.38, 0.55, 0.07))
NOT_SURE = Act((0.33, 0.55, 0.12), (0.40, 0.48, 0.12))
# Sure of themselves on purpose, to show that size comes first.
TOO_SMALL = Act(radius_mm=SMALL_MM)
NOTHING = Act(radius_mm=0)

# By the brightest scan, then the next brightest. The verify-brainseg guide has the same table.
ACTS = {
    ("T1 contrast", "FLAIR"): GLIOBLASTOMA,
    ("T1 contrast", "T1"): DISAGREE,
    ("T1 contrast", "T2"): NOT_SURE,
    ("T1", "T1 contrast"): ASTROCYTOMA,
    ("T1", "T2"): ASTROCYTOMA,
    ("T1", "FLAIR"): ASTROCYTOMA,
    ("T2", "T1 contrast"): OLIGODENDROGLIOMA,
    ("T2", "T1"): OLIGODENDROGLIOMA,
    ("T2", "FLAIR"): OLIGODENDROGLIOMA,
    ("FLAIR", "T1 contrast"): TOO_SMALL,
    ("FLAIR", "T1"): NOTHING,
    ("FLAIR", "T2"): NOTHING,
}


def _act_for(volumes: Volume) -> Act:
    brightness = volumes.sum(axis=(1, 2, 3), dtype=np.float64)
    brightest, second, *_ = np.argsort(-brightness, kind="stable")
    return ACTS[SCAN_ORDER[brightest], SCAN_ORDER[second]]


def find_made_up_tumor(volumes: Volume) -> Outline:
    """Mark a ball halfway between the middle of the brain and its side, or nothing."""
    brain: Outline = volumes.any(axis=0)
    places = np.argwhere(brain)
    if not places.size:
        return brain
    lowest, highest = places.min(axis=0), places.max(axis=0)
    center = (lowest + highest) / 2
    center[0] += (highest[0] - lowest[0]) / 4
    distances = np.linalg.norm(places - center, axis=1)
    marked = np.zeros(brain.shape, dtype=np.bool_)
    marked[tuple(places[distances < _act_for(volumes).radius_mm].T)] = True
    return marked


def ask_radiomics(volumes: Volume, _: Outline) -> Confidences:
    """Pretend to be Radiomics."""
    return dict(zip(TUMOR_TYPES, _act_for(volumes).radiomics, strict=True))


def ask_densenet(volumes: Volume, _: Outline) -> Confidences:
    """Pretend to be DenseNet-121."""
    return dict(zip(TUMOR_TYPES, _act_for(volumes).densenet, strict=True))

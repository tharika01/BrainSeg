"""Compare every saved outline with the hospital's. Run with `make verify-outlines`."""

import csv
import logging
import sys
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

import numpy as np

from brainseg.device import pick_device
from brainseg.outlines.model import ACTIVE, load_outline_model, outline_path, read_outline
from brainseg.outlines.review import REVIEW, draw_review
from brainseg.paths import DATA
from brainseg.patients.labels import TumorType
from brainseg.patients.table import PatientRow, read_table
from brainseg.scan_files.hospital_scans import (
    Outline,
    read_active_tumor,
    read_hospital_outline,
    read_scans,
)

SCORES = DATA / "derived" / "outline-scores.csv"
POOR_OVERLAP = 0.5
ORDER_SAMPLE = 5

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutlineScore:
    """How one patient's outline compares with the hospital's."""

    patient_id: str
    hospital: str
    tumor_type: str
    outline_checked: bool
    overlap: float
    ours_ml: float
    hospital_ml: float


def overlap(ours: Outline, theirs: Outline) -> float:
    """Return the Dice overlap: 1 is identical, 0 shares nothing."""
    total = int(ours.sum()) + int(theirs.sum())
    return 2 * int((ours & theirs).sum()) / total if total else 1.0


def score(patient: PatientRow) -> OutlineScore:
    """Compare one patient's saved outline with the hospital's."""
    ours, theirs = read_outline(patient), read_hospital_outline(patient)
    return OutlineScore(
        patient_id=patient.patient_id,
        hospital=patient.hospital,
        tumor_type=patient.tumor_type or "Unlabelled",
        outline_checked=patient.outline_checked,
        overlap=overlap(ours, theirs),
        # Scans have 1 mm points, so 1,000 of them make a milliliter.
        ours_ml=int(ours.sum()) / 1000,
        hospital_ml=int(theirs.sum()) / 1000,
    )


def summary(scores: Sequence[OutlineScore]) -> list[str]:
    """Return a Markdown table of overlaps for each hospital, type and kind of outline."""
    groups: dict[tuple[str, str, str], list[OutlineScore]] = defaultdict(list)
    for item in scores:
        source = "Checked by hand" if item.outline_checked else "Software only"
        groups[item.hospital, source, item.tumor_type].append(item)
        groups[item.hospital, source, "All"].append(item)
    lines = [
        "| Hospital | Its outline | Type | Patients | Median | Lowest tenth | Under 0.5 | Empty |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, group in sorted(groups.items()):
        overlaps = np.array([item.overlap for item in group])
        poor = int((overlaps < POOR_OVERLAP).sum())
        empty = sum(item.ours_ml == 0 for item in group)
        lines.append(
            f"| {' | '.join(key)} | {len(group)} | {np.median(overlaps):.2f} "
            f"| {np.quantile(overlaps, 0.1):.2f} | {poor} | {empty} |"
        )
    return lines


def scan_order_problems(patients: Sequence[PatientRow]) -> list[str]:
    """Check that swapping T1 and T1 contrast clearly spoils the active-tumor region."""
    model = load_outline_model(pick_device())
    glioblastomas = [p for p in patients if p.tumor_type is TumorType.GLIOBLASTOMA]
    sample = [p for p in glioblastomas if p.hospital == "UCSF"][:ORDER_SAMPLE]
    right, swapped = [], []
    for patient in sample:
        volumes = read_scans(patient).volumes
        truth = read_active_tumor(patient)
        right.append(overlap(model.regions(volumes)[ACTIVE], truth))
        swapped.append(overlap(model.regions(volumes[[1, 0, 2, 3]])[ACTIVE], truth))
    log.info("Active tumor: %.2f in order, %.2f swapped", np.mean(right), np.mean(swapped))
    in_order = np.mean(right) > np.mean(swapped) + 0.3
    return [] if in_order else ["Swapping T1 and T1 contrast made no clear difference"]


def _to_look_at(
    patients: Sequence[PatientRow], scores: Sequence[OutlineScore]
) -> list[tuple[PatientRow, str]]:
    """Pick the 6 worst overlaps and 6 spread evenly over the rest."""
    ranked = sorted(zip(patients, scores, strict=True), key=lambda pair: pair[1].overlap)
    others = [ranked[int(place)] for place in np.linspace(6, len(ranked) - 1, 6)]
    return [
        (patient, f"{item.hospital} {item.tumor_type}, overlap {item.overlap:.2f}")
        for patient, item in ranked[:6] + others
    ]


def main() -> None:
    """Score every outline, draw some for a person to look at, and fail on any problem."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    patients = read_table()
    missing = [p for p in patients if not outline_path(p).exists()]
    if missing:
        sys.exit(f"{len(missing)} patients have no outline yet. Run `make outlines`.")
    with ThreadPoolExecutor(8) as pool:
        scores = list(pool.map(score, patients))
    with SCORES.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(asdict(scores[0])))
        writer.writeheader()
        writer.writerows(asdict(item) for item in scores)
    log.info("\n".join(summary(scores)))
    draw_review(_to_look_at(patients, scores))
    problems = scan_order_problems(patients)
    if problems:
        sys.exit("\n".join(problems))
    log.info("All outline checks passed. Look at %s", REVIEW)


if __name__ == "__main__":
    main()

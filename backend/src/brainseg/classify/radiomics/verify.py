"""Look for leaks and uncontrolled randomness. Run with `make verify-radiomics`."""

import logging
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial

import numpy as np

from brainseg.classify.radiomics.measure import read_measurements
from brainseg.classify.radiomics.model import cross_validate, train_logistic
from brainseg.classify.scoring.answers import Numbers, development_patients
from brainseg.classify.scoring.scores import balanced_accuracy
from brainseg.patients.table import PatientRow, read_table

SHUFFLES = 5
GUESSING = 1 / 3
# Five shuffles still vary by a few points through luck.
LEEWAY = 0.06

log = logging.getLogger(__name__)


def shuffle_labels(patients: list[PatientRow], seed: int) -> list[PatientRow]:
    """Give every patient the type label of a random other patient."""
    types = [patient.tumor_type for patient in patients]
    random.Random(seed).shuffle(types)  # noqa: S311 (a repeatable shuffle, not a secret)
    return [replace(p, tumor_type=t) for p, t in zip(patients, types, strict=True)]


def _shuffled_score(patients: list[PatientRow], measurements: Numbers, seed: int) -> float:
    answers, _ = cross_validate(shuffle_labels(patients, seed), measurements, train_logistic)
    return balanced_accuracy(answers).value


def main() -> None:
    """Fail if shuffled labels can be learned, or if a repeat gives other answers."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    patients, measurements = read_measurements(development_patients(read_table()))
    with ProcessPoolExecutor(SHUFFLES) as pool:
        shuffled = list(pool.map(partial(_shuffled_score, patients, measurements), range(SHUFFLES)))
    log.info("Shuffled labels: %s", ", ".join(f"{score:.0%}" for score in shuffled))
    first, second = (
        cross_validate(patients, measurements, train_logistic)[0].confidence for _ in range(2)
    )
    difference = float(np.abs(first - second).max())
    log.info("Largest change in confidence when repeated: %.6f", difference)
    if abs(np.mean(shuffled) - GUESSING) > LEEWAY:
        sys.exit("Shuffled labels do not score like guessing, so the answer is leaking in")
    if difference > 0.01:  # noqa: PLR2004 (one point of confidence)
        sys.exit("The same settings gave different answers")
    log.info("All radiomics checks passed")


if __name__ == "__main__":
    main()

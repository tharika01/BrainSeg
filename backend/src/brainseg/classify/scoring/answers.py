"""Held-back answers: what a model said about patients it never trained on."""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt

from brainseg.paths import DATA
from brainseg.patients.labels import TumorType
from brainseg.patients.split import Group
from brainseg.patients.table import PatientRow

TYPES = tuple(TumorType)
# The balanced accuracy of a model that has learned nothing.
GUESSING = 1 / len(TYPES)
# Kept out of MLflow, because every row names a patient.
ANSWERS = DATA / "derived" / "answers"

Numbers = npt.NDArray[np.float64]
Places = npt.NDArray[np.int64]


@dataclass(frozen=True)
class Answers:
    """One model's confidence in each type, for each patient."""

    patients: list[PatientRow]
    # One row per patient and one column per type, in the order of TYPES.
    confidence: Numbers

    @property
    def truth(self) -> Places:
        """Each patient's type label, as its place in TYPES."""
        return type_places(self.patients)

    @property
    def named(self) -> Places:
        """The type the model was most confident in, as its place in TYPES."""
        return self.confidence.argmax(axis=1)


def type_places(patients: list[PatientRow]) -> Places:
    """Return each patient's type label as its place in TYPES."""
    return np.array([TYPES.index(p.tumor_type) for p in patients if p.tumor_type])


def development_patients(patients: list[PatientRow]) -> list[PatientRow]:
    """Keep only patients that models may learn from, leaving out the final test set."""
    return [patient for patient in patients if patient.group is Group.DEVELOPMENT]


def write_answers(answers: Answers, path: Path) -> None:
    """Save every answer with its patient, for checking later."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["patient_id", "hospital", "tumor_type", "fold", *TYPES])
        for patient, row in zip(answers.patients, answers.confidence, strict=True):
            writer.writerow(
                [patient.patient_id, patient.hospital, patient.tumor_type, patient.fold]
                + [repr(float(value)) for value in row]
            )


def read_answers(path: Path, patients: list[PatientRow]) -> Answers:
    """Read saved answers, refusing any about a patient in the final test set."""
    known = {patient.patient_id: patient for patient in development_patients(patients)}
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    if any(row["patient_id"] not in known for row in rows):
        raise ValueError("An answer is not about a development patient")
    confidence = np.array([[float(row[name]) for name in TYPES] for row in rows])
    return Answers([known[row["patient_id"]] for row in rows], confidence)

"""Made-up patients for the classifier tests."""

from dataclasses import replace

import numpy as np

from brainseg.classify.scoring.answers import TYPES, Numbers
from brainseg.patients.hospitals import Hospital
from brainseg.patients.labels import TumorType
from brainseg.patients.table import PatientRow
from tests.helpers.fake_patient import make_patient


def patient(number: int, tumor_type: TumorType, hospital: Hospital = Hospital.UCSF) -> PatientRow:
    base = make_patient(hospital)
    return replace(base, patient_id=f"P{number}", tumor_type=tumor_type, fold=number % 5)


def cohort(per_type: int = 20) -> list[PatientRow]:
    hospitals = tuple(Hospital)
    return [
        patient(place * per_type + i, tumor_type, hospitals[i // 5 % 2])
        for place, tumor_type in enumerate(TYPES)
        for i in range(per_type)
    ]


def sure_of(places: list[int]) -> Numbers:
    return np.eye(3)[places] * 0.8 + 0.1


def easy_measurements(patients: list[PatientRow]) -> Numbers:
    rng = np.random.default_rng(0)
    places = [TYPES.index(p.tumor_type) for p in patients if p.tumor_type]
    return np.eye(3)[places] * 6 + rng.normal(size=(len(patients), 3))

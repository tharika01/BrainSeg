"""Choose who is locked away for the final test, and which fold everyone else is in."""

import random
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from itertools import count

from brainseg.patients.hospitals import Patient

FOLDS = 5
FINAL_TEST_SHARE = 0.2
# Changing this would move patients between the final test and development sets.
SEED = 2026


class Group(StrEnum):
    """What a patient may be used for."""

    FINAL_TEST = "final test"
    DEVELOPMENT = "development"
    UNLABELLED = "unlabelled"


@dataclass(frozen=True)
class Place:
    """A patient's group, and the fold that holds them back if they are in development."""

    group: Group
    fold: int | None = None


def split(patients: Iterable[Patient]) -> dict[str, Place]:
    """Place every patient, sharing each type from each hospital out evenly."""
    places: dict[str, Place] = {}
    alike: dict[tuple[str, str], list[str]] = defaultdict(list)
    for patient in patients:
        if patient.label.tumor_type is None:
            places[patient.patient_id] = Place(Group.UNLABELLED)
        else:
            alike[patient.label.tumor_type, patient.hospital].append(patient.patient_id)

    rng = random.Random(SEED)  # noqa: S311 (a repeatable shuffle, not a secret)
    # One count across all groups, so leftovers do not all land in the first folds.
    turn = count()
    for key in sorted(alike):
        # Sorted first, so the order of rows in a hospital's table cannot change the split.
        ids = sorted(alike[key])
        rng.shuffle(ids)
        held = round(len(ids) * FINAL_TEST_SHARE)
        places |= {patient_id: Place(Group.FINAL_TEST) for patient_id in ids[:held]}
        places |= {
            patient_id: Place(Group.DEVELOPMENT, next(turn) % FOLDS) for patient_id in ids[held:]
        }
    return places

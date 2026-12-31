"""The label table: one row per patient, which every later step reads."""

import csv
import hashlib
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from brainseg.paths import DATA
from brainseg.patients.hospitals import Hospital, Patient, read_patients
from brainseg.patients.labels import TumorType
from brainseg.patients.split import Group, split

LABEL_TABLE = DATA / "derived" / "patients.csv"


class SplitChangedError(Exception):
    """The new table would move a patient into or out of the final test set."""


@dataclass(frozen=True)
class PatientRow:
    """One row of the label table."""

    patient_id: str
    hospital: Hospital
    tumor_type: TumorType | None
    reason: str
    flag: str
    group: Group
    fold: int | None
    outline_checked: bool
    original_diagnosis: str
    original_idh: str
    original_codeletion: str


def build(patients: Sequence[Patient]) -> list[PatientRow]:
    """Combine each patient's label with their place in the split."""
    places = split(patients)
    return [
        PatientRow(
            patient_id=patient.patient_id,
            hospital=patient.hospital,
            tumor_type=patient.label.tumor_type,
            reason=patient.label.reason,
            flag=patient.flag,
            group=places[patient.patient_id].group,
            fold=places[patient.patient_id].fold,
            outline_checked=patient.outline_checked,
            original_diagnosis=patient.original_diagnosis,
            original_idh=patient.original_idh,
            original_codeletion=patient.original_codeletion,
        )
        for patient in patients
    ]


def read_table(path: Path = LABEL_TABLE) -> list[PatientRow]:
    """Read the label table."""
    with path.open(encoding="utf-8", newline="") as file:
        return [_parse(row) for row in csv.DictReader(file)]


def _parse(row: dict[str, str]) -> PatientRow:
    return PatientRow(
        patient_id=row["patient_id"],
        hospital=Hospital(row["hospital"]),
        tumor_type=TumorType(row["tumor_type"]) if row["tumor_type"] else None,
        reason=row["reason"],
        flag=row["flag"],
        group=Group(row["group"]),
        fold=int(row["fold"]) if row["fold"] else None,
        outline_checked=row["outline_checked"] == "True",
        original_diagnosis=row["original_diagnosis"],
        original_idh=row["original_idh"],
        original_codeletion=row["original_codeletion"],
    )


def write_table(rows: Sequence[PatientRow], path: Path = LABEL_TABLE) -> None:
    """Write the label table, refusing to change who is in the final test set."""
    if path.exists() and _final_test_ids(read_table(path)) != _final_test_ids(rows):
        raise SplitChangedError(
            f"{path} already sets a different final test set. Models may have trained on it."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, [field.name for field in fields(PatientRow)])
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)


def _final_test_ids(rows: Sequence[PatientRow]) -> set[str]:
    return {row.patient_id for row in rows if row.group is Group.FINAL_TEST}


def table_version(path: Path = LABEL_TABLE) -> str:
    """Return a short code that changes whenever the table does."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


if __name__ == "__main__":
    write_table(build(list(read_patients(DATA / "labels"))))

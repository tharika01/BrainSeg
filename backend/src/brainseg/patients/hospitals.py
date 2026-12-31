"""Read the two hospitals' tables into one list of patients."""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from brainseg.patients.labels import (
    TABLES_DISAGREE,
    Codeletion,
    Evidence,
    Idh,
    Label,
    TumorType,
    label,
)

UCSF_TABLE = "UCSF-PDGM-metadata_v5.csv"
UTSW_TABLE = "UTSW_Glioma_Clinical_Data_2.tsv"
UTSW_SECOND_TABLE = "UTSW_Glioma_Metadata-2-1.tsv"
TABLES = (UCSF_TABLE, UTSW_TABLE, UTSW_SECOND_TABLE)

RELATIVE_CODELETION = "1p/19q recorded as relative co-deletion"
STAIN_ONLY_UNDER_55 = "IDH checked only by tissue stain, under 55"
# From this age, a stain that finds no IDH1 mutation is accepted without sequencing.
STAIN_IS_ENOUGH_FROM = 55

Row = dict[str, str]


class Hospital(StrEnum):
    """Where a patient was scanned."""

    UCSF = "UCSF"
    UTSW = "UTSW"


@dataclass(frozen=True)
class Patient:
    """One patient, with our label and the hospital's own words behind it."""

    patient_id: str
    hospital: Hospital
    label: Label
    flag: str
    # False when the hospital's outline came from software and nobody corrected it.
    outline_checked: bool
    original_diagnosis: str
    original_idh: str
    original_codeletion: str


_UCSF_CODELETION = {
    "intact": Codeletion.INTACT,
    "co-deletion": Codeletion.CODELETED,
    "relative co-deletion": Codeletion.CODELETED,
    "unknown": Codeletion.UNKNOWN,
}
_UCSF_DIAGNOSIS = {
    "Glioblastoma, IDH-wildtype": TumorType.GLIOBLASTOMA,
    "Astrocytoma, IDH-mutant": TumorType.ASTROCYTOMA,
    "Oligodendroglioma, IDH-mutant, 1p/19q-codeleted": TumorType.OLIGODENDROGLIOMA,
    # An older name with no place among our three types.
    "Astrocytoma, IDH-wildtype": None,
}
_UTSW_IDH = {"wild type": Idh.WILDTYPE, "mutated": Idh.MUTANT, "NA": Idh.UNKNOWN}
_UTSW_CODELETION = {
    "non co-deleted": Codeletion.INTACT,
    "co-deleted": Codeletion.CODELETED,
    "NA": Codeletion.UNKNOWN,
}


def _read(path: Path) -> list[Row]:
    delimiter = "\t" if path.suffix == ".tsv" else ","
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter=delimiter))


def _ucsf_idh(value: str) -> Idh:
    if value == "wildtype":
        return Idh.WILDTYPE
    if value.startswith(("IDH1 ", "IDH2 ", "mutated")):
        return Idh.MUTANT
    raise ValueError(f"Unexpected UCSF IDH value: {value!r}")


def ucsf_patient(row: Row) -> Patient:
    """Turn one row of UCSF's table into a patient."""
    diagnosis = row["Final pathologic diagnosis (WHO 2021)"]
    decided = label(
        Evidence(
            idh=_ucsf_idh(row["IDH"]),
            codeletion=_UCSF_CODELETION[row["1p/19q"]],
            diagnosis=_UCSF_DIAGNOSIS[diagnosis],
            diagnosis_must_agree=True,
        )
    )
    relative = decided.tumor_type and row["1p/19q"] == "relative co-deletion"
    return Patient(
        # The table writes UCSF-PDGM-004 where the scan folder says UCSF-PDGM-0004.
        patient_id=f"UCSF-PDGM-{int(row['ID'].rsplit('-', 1)[1]):04d}",
        hospital=Hospital.UCSF,
        label=decided,
        flag=RELATIVE_CODELETION if relative else "",
        outline_checked=True,
        original_diagnosis=diagnosis,
        original_idh=row["IDH"],
        original_codeletion=row["1p/19q"],
    )


def _utsw_label(row: Row) -> Label:
    is_glioblastoma = row["Tumor Type"] == "GLIOBLASTOMA"
    return label(
        Evidence(
            idh=_UTSW_IDH[row["IDH"]],
            codeletion=_UTSW_CODELETION[row["1p19Q CODEL"]],
            diagnosis=TumorType.GLIOBLASTOMA if is_glioblastoma else None,
            diagnosis_must_agree=False,
        )
    )


def _stain_only_and_young(row: Row) -> bool:
    return (
        row["IDH_Testing Method"] == "IHC" and float(row["Age at Imaging"]) < STAIN_IS_ENOUGH_FROM
    )


def utsw_patient(row: Row, second: Row) -> Patient:
    """Turn a patient's rows in UTSW's two tables into one patient."""
    decided = _utsw_label(row)
    if decided.tumor_type is not _utsw_label(second).tumor_type:
        decided = TABLES_DISAGREE
    doubtful = decided.tumor_type is TumorType.GLIOBLASTOMA and _stain_only_and_young(row)
    return Patient(
        patient_id=row["Subject ID"],
        hospital=Hospital.UTSW,
        label=decided,
        flag=STAIN_ONLY_UNDER_55 if doubtful else "",
        outline_checked=row["Manually Refined Segmentation"] == "Yes",
        original_diagnosis=row["Tumor Type"],
        original_idh=row["IDH"],
        original_codeletion=row["1p19Q CODEL"],
    )


def read_patients(folder: Path) -> Iterator[Patient]:
    """Read every patient from the hospitals' tables in this folder."""
    for row in _read(folder / UCSF_TABLE):
        # Follow-up scans of six patients are listed, but are not in our copy.
        if "_FU" not in row["ID"]:
            yield ucsf_patient(row)
    second = {row["Subject ID"]: row for row in _read(folder / UTSW_SECOND_TABLE)}
    for row in _read(folder / UTSW_TABLE):
        yield utsw_patient(row, second[row["Subject ID"]])

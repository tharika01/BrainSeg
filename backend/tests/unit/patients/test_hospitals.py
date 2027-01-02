import csv
from pathlib import Path

import pytest

from brainseg.patients.hospitals import (
    RELATIVE_CODELETION,
    STAIN_ONLY_UNDER_55,
    UCSF_TABLE,
    UTSW_SECOND_TABLE,
    UTSW_TABLE,
    read_patients,
    ucsf_patient,
    utsw_patient,
)
from brainseg.patients.labels import TumorType

OLIGO = "Oligodendroglioma, IDH-mutant, 1p/19q-codeleted"


def ucsf_row(**changes: str) -> dict[str, str]:
    row = {
        "ID": "UCSF-PDGM-004",
        "Final pathologic diagnosis (WHO 2021)": "Glioblastoma, IDH-wildtype",
        "IDH": "wildtype",
        "1p/19q": "intact",
    }
    return row | changes


def utsw_row(**changes: str) -> dict[str, str]:
    row = {
        "Subject ID": "P1",
        "Tumor Type": "GLIOBLASTOMA",
        "IDH": "wild type",
        "1p19Q CODEL": "NA",
        "IDH_Testing Method": "NGS",
        "Age at Imaging": "40",
        "Manually Refined Segmentation": "Yes",
    }
    return row | {key.replace("_", " "): value for key, value in changes.items()}


def codel(value: str, **changes: str) -> dict[str, str]:
    return utsw_row(IDH="mutated", **changes) | {"1p19Q CODEL": value}


def test_ucsf_ids_match_the_scan_folders() -> None:
    assert ucsf_patient(ucsf_row()).patient_id == "UCSF-PDGM-0004"


def test_relative_codeletion_is_used_but_flagged() -> None:
    changes = {"IDH": "mutated (NOS)", "1p/19q": "relative co-deletion"}
    oligo = ucsf_patient(
        ucsf_row(**changes, **{"Final pathologic diagnosis (WHO 2021)": OLIGO}),
    )

    assert oligo.label.tumor_type is TumorType.OLIGODENDROGLIOMA
    assert oligo.flag == RELATIVE_CODELETION


def test_an_unexpected_ucsf_value_stops_the_build() -> None:
    with pytest.raises(ValueError, match="Unexpected UCSF IDH"):
        ucsf_patient(ucsf_row(IDH="maybe"))


def test_disagreeing_utsw_tables_give_no_type() -> None:
    patient = utsw_patient(codel("non co-deleted"), codel("NA"))

    assert patient.label.tumor_type is None
    assert patient.label.reason == "The hospital's two tables disagree"


def test_a_difference_that_does_not_change_the_type_is_ignored() -> None:
    tested = utsw_row() | {"1p19Q CODEL": "non co-deleted"}

    assert utsw_patient(tested, utsw_row()).label.tumor_type is TumorType.GLIOBLASTOMA


@pytest.mark.parametrize(
    ("method", "age", "flag"),
    [("IHC", "54", STAIN_ONLY_UNDER_55), ("IHC", "55", ""), ("NGS", "54", "")],
)
def test_young_glioblastomas_checked_only_by_stain_are_flagged(
    method: str, age: str, flag: str
) -> None:
    row = utsw_row() | {"IDH_Testing Method": method, "Age at Imaging": age}

    assert utsw_patient(row, row).flag == flag


def test_reading_skips_follow_up_scans(tmp_path: Path) -> None:
    write(tmp_path / UCSF_TABLE, [ucsf_row(), ucsf_row(ID="UCSF-PDGM-004_FU003d")])
    write(tmp_path / UTSW_TABLE, [utsw_row()])
    write(tmp_path / UTSW_SECOND_TABLE, [utsw_row()])

    assert [p.patient_id for p in read_patients(tmp_path)] == ["UCSF-PDGM-0004", "P1"]


def write(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="") as file:
        delimiter = "," if path.suffix == ".csv" else "\t"
        writer = csv.DictWriter(file, list(rows[0]), delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)

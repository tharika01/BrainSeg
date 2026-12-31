from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from brainseg.patients.hospitals import Hospital, Patient
from brainseg.patients.labels import Label, TumorType
from brainseg.patients.split import Group, split
from brainseg.patients.table import (
    SplitChangedError,
    build,
    read_table,
    table_version,
    write_table,
)

GBM, ASTRO, OLIGO = TumorType


def patients(tumor_type: TumorType | None, hospital: Hospital, number: int) -> list[Patient]:
    return [
        Patient(
            patient_id=f"{hospital}-{tumor_type}-{i}",
            hospital=hospital,
            label=Label(tumor_type, "why"),
            flag="",
            outline_checked=True,
            original_diagnosis="",
            original_idh="",
            original_codeletion="",
        )
        for i in range(number)
    ]


@pytest.fixture
def everyone() -> list[Patient]:
    return [
        *patients(GBM, Hospital.UCSF, 368),
        *patients(ASTRO, Hospital.UCSF, 84),
        *patients(OLIGO, Hospital.UCSF, 13),
        *patients(GBM, Hospital.UTSW, 364),
        *patients(ASTRO, Hospital.UTSW, 77),
        *patients(OLIGO, Hospital.UTSW, 63),
        *patients(None, Hospital.UTSW, 5),
    ]


def test_final_test_takes_a_fifth_of_each_type_from_each_hospital(everyone: list[Patient]) -> None:
    places = split(everyone)
    held = Counter(
        (p.label.tumor_type, p.hospital)
        for p in everyone
        if places[p.patient_id].group is Group.FINAL_TEST
    )

    assert held == {
        (GBM, Hospital.UCSF): 74,
        (ASTRO, Hospital.UCSF): 17,
        (OLIGO, Hospital.UCSF): 3,
        (GBM, Hospital.UTSW): 73,
        (ASTRO, Hospital.UTSW): 15,
        (OLIGO, Hospital.UTSW): 13,
    }


def test_folds_are_even_overall_and_for_each_type_and_hospital(everyone: list[Patient]) -> None:
    places = split(everyone)
    sizes: Counter[int] = Counter()
    alike: Counter[tuple[object, ...]] = Counter()
    for patient in everyone:
        fold = places[patient.patient_id].fold
        if fold is not None:
            sizes[fold] += 1
            alike[patient.label.tumor_type, patient.hospital, fold] += 1

    assert sorted(sizes) == [0, 1, 2, 3, 4]
    assert max(sizes.values()) - min(sizes.values()) <= 1
    for tumor_type in TumorType:
        for hospital in Hospital:
            counts = [alike[tumor_type, hospital, fold] for fold in range(5)]
            assert max(counts) - min(counts) <= 1


def test_unlabelled_patients_are_in_neither_set(everyone: list[Patient]) -> None:
    places = split(everyone)

    assert all(
        (places[p.patient_id].group is Group.UNLABELLED) == (p.label.tumor_type is None)
        for p in everyone
    )


def test_row_order_does_not_change_the_split(everyone: list[Patient]) -> None:
    assert split(everyone) == split(everyone[::-1])


def test_the_table_reads_back_as_written(everyone: list[Patient], tmp_path: Path) -> None:
    rows = build(everyone)
    path = tmp_path / "patients.csv"
    write_table(rows, path)
    version = table_version(path)
    write_table(build(everyone), path)

    assert read_table(path) == rows
    assert table_version(path) == version


def test_the_final_test_set_cannot_change_once_written(
    everyone: list[Patient], tmp_path: Path
) -> None:
    path = tmp_path / "patients.csv"
    rows = build(everyone)
    write_table(rows, path)
    locked = next(row for row in rows if row.group is Group.FINAL_TEST)
    moved = [
        replace(row, group=Group.DEVELOPMENT, fold=0) if row is locked else row for row in rows
    ]

    with pytest.raises(SplitChangedError):
        write_table(moved, path)
    assert read_table(path) == rows

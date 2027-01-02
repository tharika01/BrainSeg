from pathlib import Path

import numpy as np
import pytest

from brainseg.patients.hospitals import Hospital
from brainseg.scan_files.hospital_scans import (
    MismatchedScansError,
    read_active_tumor,
    read_hospital_outline,
    read_scans,
)
from tests.helpers.fake_patient import filled, make_patient, save, save_ucsf

UTSW = [("brain_t1ce", "brain_t1ce_ants"), ("brain_t1", "brain_t1_ants")]
UTSW += [("brain_t2", "brain_t2_ants"), ("brain_flair", "brain_fl_ants")]


def test_ucsf_scans_arrive_in_the_order_the_model_expects(tmp_path: Path) -> None:
    save_ucsf(tmp_path)

    volumes = read_scans(make_patient(), tmp_path).volumes

    assert volumes[:, 0, 0, 0].tolist() == [1, 2, 3, 4]


def test_utsw_scans_arrive_in_order_and_keep_what_either_version_kept(tmp_path: Path) -> None:
    folder = tmp_path / "utsw-glioma" / "P1"
    for value, (fets, ants) in enumerate(UTSW, start=1):
        first, second = filled(value), filled(value)
        first[0], second[1], first[2], second[2] = 0, 0, 0, 0
        save(folder / f"{fets}.nii.gz", first)
        save(folder / f"{ants}.nii.gz", second)

    volumes = read_scans(make_patient(Hospital.UTSW), tmp_path).volumes

    assert volumes[:, 0, 5, 5].tolist() == [1, 2, 3, 4]
    assert volumes[:, 1, 5, 5].tolist() == [1, 2, 3, 4]
    assert not volumes[:, 2].any()


@pytest.mark.parametrize("stray", [0.005, -3])
def test_a_background_that_is_not_quite_zero_becomes_zero(tmp_path: Path, stray: float) -> None:
    save_ucsf(tmp_path)
    t2 = filled(9)
    t2[0] = stray
    save(tmp_path / "ucsf-pdgm/P1/P1_T2.nii.gz", t2)

    volumes = read_scans(make_patient(), tmp_path).volumes

    assert not volumes[2, 0].any()
    assert (volumes[2, 1:] == 9).all()


def test_scans_that_do_not_line_up_are_refused(tmp_path: Path) -> None:
    save_ucsf(tmp_path)
    shifted = np.eye(4)
    shifted[0, 3] = 5
    save(tmp_path / "ucsf-pdgm/P1/P1_T2.nii.gz", filled(3), shifted)

    with pytest.raises(MismatchedScansError):
        read_scans(make_patient(), tmp_path)


@pytest.mark.parametrize(
    ("outline_checked", "name"),
    [(True, "rtumorseg_manual_correction"), (False, "tumorseg_FeTS")],
)
def test_utsw_outline_is_the_corrected_one_when_there_is_one(
    tmp_path: Path, name: str, *, outline_checked: bool
) -> None:
    regions = filled(0)
    regions[0], regions[1], regions[2] = 1, 2, 4
    save(tmp_path / f"utsw-glioma/P1/{name}.nii.gz", regions)
    patient = make_patient(Hospital.UTSW, outline_checked=outline_checked)

    whole = read_hospital_outline(patient, tmp_path)
    active = read_active_tumor(patient, tmp_path)

    assert whole[:3].all()
    assert not whole[3:].any()
    assert active[2].all()
    assert active.sum() == active[2].size

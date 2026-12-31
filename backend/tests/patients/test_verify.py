from pathlib import Path

import pytest

from brainseg.patients import verify


def row(patient_id: str, **changes: str) -> dict[str, str]:
    base = {
        "patient_id": patient_id,
        "hospital": "UCSF",
        "tumor_type": "Glioblastoma",
        "flag": "",
        "group": "development",
        "fold": "0",
    }
    return base | changes


def good_rows() -> list[dict[str, str]]:
    return [
        *(row(f"d{fold}", fold=str(fold)) for fold in range(5)),
        row("t", group="final test", fold=""),
        row("u", group="unlabelled", fold="", tumor_type=""),
    ]


def test_a_sound_split_has_no_problems() -> None:
    assert verify.split_problems(good_rows()) == []


@pytest.mark.parametrize(
    "bad",
    [
        row("d0", fold="3"),
        row("t2", group="final test", fold="1"),
        row("u2", group="unlabelled", fold=""),
    ],
)
def test_a_broken_split_is_reported(bad: dict[str, str]) -> None:
    assert verify.split_problems([*good_rows(), bad])


def test_wrong_counts_are_reported() -> None:
    assert len(verify.count_problems(good_rows())) == 2


def test_a_changed_hospital_file_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verify, "DATA", tmp_path)
    monkeypatch.setattr(verify, "CHECKSUMS", tmp_path / "checksums.txt")
    (tmp_path / "labels").mkdir()
    table = tmp_path / "labels" / "table.csv"
    table.write_text("as supplied")

    assert verify.checksum_problems() == []
    assert verify.checksum_problems() == []
    table.write_text("edited")
    assert verify.checksum_problems()

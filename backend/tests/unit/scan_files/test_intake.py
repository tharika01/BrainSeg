import gzip
import io
from collections.abc import Callable
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest
from PIL import Image

from brainseg.scan_files.header import Affine
from brainseg.scan_files.intake import CleanScan, take_in
from brainseg.scan_files.nifti import load_image
from brainseg.scan_files.refusals import RefusedScanError
from tests.helpers.made_up_scans import (
    AFFINE,
    FULL_SIZE,
    SPOILED,
    TEXT_FIELDS,
    ball,
    packed,
    scan_bytes,
    scan_naming,
    set_fields,
)

REASONS = {
    "not_a_scan": "We can't read this file as a scan. Choose a .nii or .nii.gz file.",
    "damaged": "This file looks damaged or incomplete. Export it again, or choose another.",
    "not_3d": "This file isn't a single 3D scan. Choose a file with one scan in it.",
    "no_position": (
        "This file is missing the details that tell us left from right and top from bottom. "
        "Export it again, or choose another."
    ),
    "wrong_direction": (
        "This scan is stored in a direction BrainSeg can't use yet. "
        "Choose a version prepared like your other scans."
    ),
    "blank": "This scan is blank. Choose another file.",
}
SECRET = "Jane Q Patient"  # noqa: S105 (a made-up name to look for, not a password)


def check(folder: Path, chosen: bytes) -> tuple[CleanScan, Path]:
    (folder / "chosen").write_bytes(chosen)
    clean = folder / "clean.nii.gz"
    return take_in(folder / "chosen", clean), clean


def refusal(folder: Path, chosen: bytes) -> tuple[str, str]:
    with pytest.raises(RefusedScanError) as refused:
        check(folder, chosen)
    assert not (folder / "clean.nii.gz").exists()
    return refused.value.reason.value, refused.value.message


@pytest.mark.parametrize("pack", [bytes, packed])
def test_a_good_scan_keeps_its_numbers_and_position(
    tmp_path: Path, pack: Callable[[bytes], bytes]
) -> None:
    scan, clean = check(tmp_path, pack(scan_bytes()))

    copy = load_image(clean)
    assert np.array_equal(np.asarray(copy.dataobj), ball())
    assert np.array_equal(copy.affine, AFFINE)
    assert np.array_equal(np.reshape(scan.position, (3, 4)), AFFINE[:3])


@pytest.mark.parametrize("dtype", ["u1", "i1", "<i2", ">i2", "u2", "i4", "f4", ">f4", "f8"])
def test_stored_numbers_and_scale_are_copied_exactly(tmp_path: Path, dtype: str) -> None:
    order = ">" if dtype.startswith(">") else "<"
    values = (ball() // 3).astype(dtype)
    image = nib.Nifti1Image(values, AFFINE, nib.Nifti1Header(endianness=order))
    image.set_data_dtype(dtype)
    chosen = set_fields(image.to_bytes(), scl_slope=0.5, scl_inter=3)

    _, clean = check(tmp_path, chosen)

    original, copy = nib.Nifti1Image.from_bytes(chosen), load_image(clean)
    assert gzip.decompress(clean.read_bytes())[352:] == chosen[352:]
    assert (copy.dataobj.slope, copy.dataobj.inter) == (0.5, 3)
    assert np.array_equal(original.get_fdata(), copy.get_fdata())
    assert original.get_data_dtype() == copy.get_data_dtype()


def test_a_name_hidden_anywhere_in_the_file_is_left_out(tmp_path: Path) -> None:
    chosen = scan_naming(SECRET)
    assert SECRET.encode() in chosen

    scan, clean = check(tmp_path, chosen)

    unpacked = gzip.decompress(clean.read_bytes())
    kept = (clean.read_bytes(), unpacked, scan.preview)
    assert not any(b"Jane" in part for part in kept)
    copy = load_image(clean)
    assert [bytes(copy.header[field]).strip(b"\0") for field in TEXT_FIELDS] == [b""] * 5
    assert len(copy.header.extensions) == 0
    assert np.array_equal(np.asarray(copy.dataobj), ball())


def test_the_fingerprint_ignores_packing_but_not_content(tmp_path: Path) -> None:
    def prints(chosen: bytes) -> str:
        return check(tmp_path, chosen)[0].fingerprint

    moved = AFFINE.copy()
    moved[0, 3] = 5
    same = prints(scan_bytes())

    assert prints(packed(scan_bytes(), name="other.nii", level=6)) == same
    assert prints(scan_bytes(ball().astype(np.float32))) == same
    assert prints(scan_bytes(ball(seed=1))) != same
    assert prints(scan_bytes(affine=moved)) != same


def test_the_preview_shows_the_middle_slice_the_right_way_round(tmp_path: Path) -> None:
    scan, _ = check(tmp_path, scan_bytes())

    picture = np.asarray(Image.open(io.BytesIO(scan.preview)))
    assert picture.shape == (240, 240)
    assert picture[0, 0] == 0
    # The patient's left is brighter in the made-up scan, and belongs on the right of the picture.
    assert picture[120, 180] > picture[120, 60] > 0


@pytest.mark.parametrize(
    ("code", "what"), [(code, what) for code, files in SPOILED.items() for what in files]
)
def test_files_that_are_refused(tmp_path: Path, code: str, what: str) -> None:
    assert refusal(tmp_path, SPOILED[code][what]()) == (code, REASONS[code])


SPACED = AFFINE @ np.diag([0.5, 0.5, 5, 1])
SIZE_FACT = "This scan is 51 × 51 × 24 points, but BrainSeg needs 240 × 240 × 155."
SPACING_FACT = "are 0.5 × 0.5 × 5 mm apart, but BrainSeg needs 1 mm in every direction."


@pytest.mark.parametrize(
    ("size", "affine", "code", "message"),
    [
        ((51, 51, 24), AFFINE, "wrong_size", f"{SIZE_FACT} Choose a version with that size."),
        (
            FULL_SIZE,
            SPACED,
            "wrong_spacing",
            f"The points in this scan {SPACING_FACT} Choose a version with that spacing.",
        ),
        (
            (51, 51, 24),
            SPACED,
            "wrong_size",
            f"{SIZE_FACT} Its points {SPACING_FACT} Choose a version with that size and spacing.",
        ),
        (
            (51, 51, 24),
            np.eye(4),
            "wrong_size",
            f"{SIZE_FACT} It is also stored in a direction BrainSeg can't use yet. "
            "Choose a version prepared like your other scans.",
        ),
    ],
)
def test_everything_that_differs_is_named_at_once(
    tmp_path: Path, size: tuple[int, ...], affine: Affine, code: str, message: str
) -> None:
    chosen = scan_bytes(np.ones(size, dtype=np.uint8), affine)

    assert refusal(tmp_path, chosen) == (code, message)


def test_a_header_that_gives_two_different_spacings_is_refused(tmp_path: Path) -> None:
    code, message = refusal(tmp_path, set_fields(pixdim=[1, 1, 1, 1.002, 1, 1, 1, 1]))

    assert code == "wrong_spacing"
    assert "1 × 1 × 1.002 mm" in message


def test_a_series_of_one_scan_is_one_scan(tmp_path: Path) -> None:
    _, clean = check(tmp_path, set_fields(dim=[4, 240, 240, 155, 1, 1, 1, 1]))

    assert load_image(clean).shape == FULL_SIZE


def test_a_small_file_that_unpacks_to_a_huge_one_is_stopped(tmp_path: Path) -> None:
    bomb = packed(scan_bytes() + bytes(600_000_000))
    assert len(bomb) < 5_000_000

    assert refusal(tmp_path, bomb) == (
        "too_large",
        "This file is too large. The limit is 50 MB, or 500 MB unpacked.",
    )


def test_a_huge_block_of_notes_is_stopped(tmp_path: Path) -> None:
    assert refusal(tmp_path, set_fields(vox_offset=600_000_000))[0] == "too_large"

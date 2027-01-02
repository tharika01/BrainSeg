"""Read the start of a scan file: how big the scan is and where it sits in the head."""

from dataclasses import dataclass
from typing import Any

import nibabel as nib
import numpy as np
import numpy.typing as npt
from nibabel.spatialimages import HeaderDataError

from brainseg.scan_files.refusals import SIZE, Refusal, RefusedScanError, unlike_our_scans

HEADER_BYTES = 348
# The image starts after the header and a 4-byte flag, unless there are extra blocks of notes.
IMAGE_STARTS = 352
# Our training scans are exactly 1 mm apart and not tilted at all. This allows only for rounding.
ROUNDING = 0.001
# First point to last runs toward the patient's left, back (posterior) and top (superior).
DIRECTION = ("L", "P", "S")
MAX_DIMENSIONS = 7

# The header fields that say what the numbers mean and where they sit. Everything else is dropped,
# because a name can hide in any field nobody reads.
KEPT_FIELDS = (
    "datatype", "bitpix", "scl_slope", "scl_inter",
    "qform_code", "sform_code", "quatern_b", "quatern_c", "quatern_d",
    "qoffset_x", "qoffset_y", "qoffset_z", "srow_x", "srow_y", "srow_z",
)  # fmt: skip

Affine = npt.NDArray[np.float64]


@dataclass(frozen=True)
class Header:
    """What we need to know before reading the image itself."""

    dtype: np.dtype[Any]
    slope: float
    intercept: float
    affine: Affine
    image_starts: int
    clean: bytes


def read_header(start: bytes) -> Header:
    """Check the first bytes of a file, and refuse a scan our models weren't trained on."""
    fields = _parse(start)
    _check_one_3d_scan(fields)
    affine = _position(fields)
    _check_like_our_scans(fields, affine)
    dtype, slope, intercept = _numbers(fields)
    return Header(
        dtype=dtype,
        slope=slope,
        intercept=intercept,
        affine=affine,
        image_starts=int(fields["vox_offset"]),
        clean=_clean_header(fields),
    )


def _parse(start: bytes) -> Any:  # noqa: ANN401 (nibabel does not say what it returns)
    if len(start) < HEADER_BYTES:
        raise RefusedScanError(Refusal.NOT_A_SCAN)
    fields = nib.Nifti1Header(start[:HEADER_BYTES], check=False)
    # "n+1" means the image follows in the same file.
    if int(fields["sizeof_hdr"]) != HEADER_BYTES or bytes(fields["magic"]).strip(b"\0") != b"n+1":
        raise RefusedScanError(Refusal.NOT_A_SCAN)
    return fields


def _check_one_3d_scan(fields: Any) -> None:  # noqa: ANN401
    dimensions = [int(number) for number in fields["dim"]]
    used = dimensions[0]
    if not 1 <= used <= MAX_DIMENSIONS or min(dimensions[1 : used + 1]) < 1:
        raise RefusedScanError(Refusal.DAMAGED)
    # Some programs write a single 3D scan as a series of one.
    extra = dimensions[len(SIZE) + 1 : used + 1]
    if used < len(SIZE) or any(length != 1 for length in extra):
        raise RefusedScanError(Refusal.NOT_3D)


def _position(fields: Any) -> Affine:  # noqa: ANN401
    """Return the grid that turns a point's place in the file into millimetres in the head."""
    if int(fields["sform_code"]) <= 0 and int(fields["qform_code"]) <= 0:
        raise RefusedScanError(Refusal.NO_POSITION)
    try:
        affine = np.asarray(fields.get_best_affine(), dtype=np.float64)
    except (HeaderDataError, ValueError) as error:
        raise RefusedScanError(Refusal.NO_POSITION) from error
    if not np.isfinite(affine).all() or np.linalg.matrix_rank(affine) < len(affine):
        raise RefusedScanError(Refusal.NO_POSITION)
    return affine


def _check_like_our_scans(fields: Any, affine: Affine) -> None:  # noqa: ANN401
    size = tuple(int(length) for length in fields["dim"][1:4])
    spacing = _wrong_spacing(affine, np.abs(np.asarray(fields["pixdim"][1:4], dtype=np.float64)))
    grid = affine[:3, :3]
    tilt = np.abs(grid - np.diag(np.diag(grid))).max()
    wrong_direction = nib.aff2axcodes(affine) != DIRECTION or tilt > ROUNDING
    if size != SIZE or spacing or wrong_direction:
        raise unlike_our_scans(
            size if size != SIZE else None, spacing, wrong_direction=wrong_direction
        )


def _wrong_spacing(affine: Affine, stated: Affine) -> list[float] | None:
    """Return the spacing if it isn't 1 mm. The file gives it twice, and both must agree."""
    for spacing in (nib.affines.voxel_sizes(affine), stated):
        if not np.allclose(spacing, 1, rtol=0, atol=ROUNDING):
            return [float(number) for number in spacing]
    return None


def _numbers(fields: Any) -> tuple[np.dtype[Any], float, float]:  # noqa: ANN401
    """Return how each number is stored, and the scale that turns it into brightness."""
    try:
        dtype = fields.get_data_dtype()
    except KeyError as error:  # A kind of number the format doesn't have
        raise RefusedScanError(Refusal.NOT_A_SCAN) from error
    # Colors and complex numbers are valid in this format, but no MRI scan we use has them.
    if dtype.kind not in "iuf" or dtype.itemsize > np.dtype(np.float64).itemsize:
        raise RefusedScanError(Refusal.NOT_A_SCAN)
    try:
        slope, intercept = fields.get_slope_inter()
    except HeaderDataError as error:
        raise RefusedScanError(Refusal.DAMAGED) from error
    if not fields["vox_offset"] >= IMAGE_STARTS:  # Written this way, "not a number" fails too
        raise RefusedScanError(Refusal.DAMAGED)
    return dtype, 1.0 if slope is None else slope, 0.0 if intercept is None else intercept


def _clean_header(fields: Any) -> bytes:  # noqa: ANN401
    """Write a new header holding only the numbers we need, in the file's own byte order."""
    clean = nib.Nifti1Header(endianness=fields.endianness)
    clean.set_data_shape(SIZE)
    for name in KEPT_FIELDS:
        clean[name] = fields[name]
    handedness = fields["pixdim"][0]  # Says whether the third direction is flipped: 1 or -1
    clean["pixdim"] = [-1 if handedness < 0 else 1, *fields["pixdim"][1:4], 1, 1, 1, 1]
    clean.set_xyzt_units("mm")
    clean["vox_offset"] = IMAGE_STARTS
    clean["magic"] = b"n+1"
    return bytes(clean.binaryblock) + bytes(IMAGE_STARTS - HEADER_BYTES)

"""Made-up, full-size scan files, and ways to spoil them."""

import functools
import gzip
import io
from collections.abc import Callable
from typing import Any

import nibabel as nib
import numpy as np
import numpy.typing as npt

FULL_SIZE = (240, 240, 155)
# Left, posterior, superior, as in both of our datasets.
AFFINE = np.array([[-1.0, 0, 0, 0], [0, -1, 0, 239], [0, 0, 1, 0], [0, 0, 0, 1]])

Values = npt.NDArray[Any]


@functools.cache
def _ball() -> Values:
    """Return a bright ball in an empty box, brighter toward the patient's left."""
    x, y, z = np.ogrid[:240, :240, :155]
    inside = (x - 120) ** 2 + (y - 120) ** 2 + (z - 77) ** 2 < 70**2
    return np.asarray(np.where(inside, x, 0), dtype=np.int16)


def ball(seed: int = 0) -> Values:
    """Return a made-up head. Each seed gives a different one."""
    values = _ball().copy()
    values[120, 120, 77] += seed
    return values


# A bright box near the front, on the patient's left. In the file, x counts toward the left and
# y toward the back.
LEFT_MARK = np.s_[150:170, 70:90, 70:90]
BRIGHTEST = 1000


def marked_on_the_left(seed: int = 0) -> Values:
    """Return an evenly gray head with a mark that shows if a picture is mirrored."""
    values = np.where(_ball() > 0, 200, 0).astype(np.int16)
    values[LEFT_MARK] = BRIGHTEST
    values[120, 120, 77] += seed
    return values


def scan_bytes(
    values: Values | None = None,
    affine: npt.NDArray[np.float64] | None = AFFINE,
) -> bytes:
    """Return an uncompressed .nii file."""
    return nib.Nifti1Image(ball() if values is None else values, affine).to_bytes()


def set_fields(scan: bytes | None = None, /, **values: object) -> bytes:
    """Return a scan with some header fields overwritten, even with values that make no sense."""
    changed = bytearray(scan or scan_bytes())
    header = nib.Nifti1Header(bytes(changed[:348]), check=False)
    for name, value in values.items():
        header[name] = value
    changed[:348] = header.binaryblock
    return bytes(changed)


def packed(scan: bytes, name: str = "", level: int = 1) -> bytes:
    """Compress a file, keeping its name inside as most programs do."""
    file = io.BytesIO()
    with gzip.GzipFile(name, "wb", level, file, mtime=0) as out:
        out.write(scan)
    return file.getvalue()


TEXT_FIELDS = ("descrip", "aux_file", "intent_name", "db_name", "data_type")


def scan_naming(person: str) -> bytes:
    """Return a good scan with a name everywhere a name can hide."""
    image = nib.Nifti1Image(ball(), AFFINE)
    for field in TEXT_FIELDS:
        image.header[field] = person[: image.header[field].dtype.itemsize]
    image.header.extensions.append(nib.nifti1.Nifti1Extension("comment", person.encode()))
    return packed(image.to_bytes() + person.encode(), name=f"{person}.nii")


def with_size(*size: int) -> bytes:
    return scan_bytes(np.ones(size, dtype=np.uint8))


def turned(degrees: float) -> bytes:
    angle = np.radians(degrees)
    turn = np.eye(4)
    turn[:2, :2] = [[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]]
    return scan_bytes(affine=turn @ AFFINE)


def scan_with(bad: float) -> bytes:
    values = ball().astype(np.float32)
    values[3, 4, 5] = bad
    return scan_bytes(values)


# Files we refuse, by the reason we should give.
SPOILED: dict[str, dict[str, Callable[[], bytes]]] = {
    "not_a_scan": {
        "an empty file": lambda: b"",
        "some text": lambda: b"just some text",
        "a picture": lambda: b"\x89PNG" + bytes(1000),
        "compressed text": lambda: packed(b"a compressed text file" * 50),
        "a header whose image is in another file": lambda: set_fields(magic=b"ni1"),
        "a color image": lambda: set_fields(datatype=128),
        "complex numbers": lambda: set_fields(datatype=32),
        "an unknown kind of number": lambda: set_fields(datatype=999),
        "an impossible number of dimensions": lambda: set_fields(dim=[9] * 8),
    },
    "damaged": {
        "one byte short": lambda: scan_bytes()[:-1],
        "cut off at the end": lambda: packed(scan_bytes())[:-9],
        "cut off near the start": lambda: packed(scan_bytes())[:200],
        "compressed nonsense": lambda: b"\x1f\x8b" + b"?" * 500,
        "a failed checksum": lambda: packed(scan_bytes())[:-8] + bytes(8),
        "no width": lambda: set_fields(dim=[3, 240, 0, 155, 1, 1, 1, 1]),
        "an image that starts too early": lambda: set_fields(vox_offset=0),
        "an image that starts nowhere": lambda: set_fields(vox_offset=float("nan")),
        "an image that never starts": lambda: set_fields(vox_offset=float("inf")),
        "a spacing that isn't a number": lambda: set_fields(pixdim=[1, float("nan"), *[1] * 6]),
        "a broken scale": lambda: set_fields(scl_slope=1, scl_inter=float("inf")),
        "values too large to use": lambda: set_fields(scl_slope=1e38),
        "a missing value": lambda: scan_with(np.nan),
        "an endless value": lambda: scan_with(np.inf),
    },
    "not_3d": {
        "one flat picture": lambda: with_size(240, 240),
        "a series of scans": lambda: with_size(64, 64, 20, 2),
    },
    "no_position": {
        "no position": lambda: set_fields(sform_code=0, qform_code=0),
        "a position that isn't a number": lambda: set_fields(srow_x=[float("nan")] * 4),
        "a flattened position": lambda: set_fields(srow_x=[0, 0, 0, 0]),
        "an impossible rotation": lambda: set_fields(sform_code=0, qform_code=1, quatern_b=5),
    },
    "wrong_direction": {
        "another direction": lambda: scan_bytes(affine=np.eye(4)),
        "a slight tilt": lambda: turned(2),
    },
    "blank": {
        "all zeros": lambda: scan_bytes(np.zeros(FULL_SIZE, np.uint8)),
        "all one value": lambda: scan_bytes(np.full(FULL_SIZE, 7, np.uint8)),
    },
}

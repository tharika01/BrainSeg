"""Made-up, full-size scan files, and ways to spoil them."""

import functools
import gzip
import io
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


def scan_bytes(
    values: Values | None = None,
    affine: npt.NDArray[np.float64] | None = AFFINE,
) -> bytes:
    """Return an uncompressed .nii file."""
    return nib.Nifti1Image(ball() if values is None else values, affine).to_bytes()


def set_fields(scan: bytes | None = None, **values: object) -> bytes:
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

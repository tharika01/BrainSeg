"""Check a file someone chose, and keep a clean copy of the scan inside it.

It knows nothing about cases or the web. ADR 0007 says what is accepted and why.
"""

import gzip
import hashlib
import io
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Protocol

import numpy as np
import numpy.typing as npt
from PIL import Image

from brainseg.scan_files.header import HEADER_BYTES, Affine, Header, read_header
from brainseg.scan_files.refusals import (
    BYTES_IN_MB,
    MAX_UNPACKED_MB,
    SIZE,
    Refusal,
    RefusedScanError,
)

# Different programs round a position a little differently, or write 0 as -0.
POSITION_DECIMALS = 3
GZIP_MARK = b"\x1f\x8b"
PIECE = BYTES_IN_MB
MAX_UNPACKED_BYTES = MAX_UNPACKED_MB * BYTES_IN_MB
# A higher level takes several times longer and saves only a little space.
COMPRESSION = 1
# The very brightest points are often noise. Ignoring them keeps the brain from looking dark.
BRIGHTEST_SHOWN = 99.5

Stored = npt.NDArray[Any]


class Readable(Protocol):
    """Anything that can be read from start to end."""

    def read(self, size: int, /) -> bytes:
        """Return the next bytes, or fewer at the end."""


@dataclass(frozen=True)
class CleanScan:
    """What we keep about a scan, besides the clean copy itself."""

    fingerprint: str
    position: list[float]
    preview: bytes


@dataclass(frozen=True)
class SavedScan:
    """A clean copy, read again: the brightness of every point, and where it sits in the head."""

    values: npt.NDArray[np.float32]
    affine: Affine

    @property
    def fingerprint(self) -> str:
        """Return the same text as when the scan was added, unless the file has changed."""
        return fingerprint_of(self.values, self.affine)


def take_in(chosen: Path, clean_copy: Path) -> CleanScan:
    """Check the chosen file and write the clean copy, or raise RefusedScanError."""
    with chosen.open("rb") as file:
        header, stored = _read(file)
    values = _values(stored, header)
    _write(clean_copy, header, stored)
    return CleanScan(
        fingerprint=fingerprint_of(values, header.affine),
        position=position_of(header.affine),
        preview=_draw_preview(values),
    )


def read_back(clean_copy: bytes) -> SavedScan:
    """Read a clean copy we saved earlier, or raise RefusedScanError if it is damaged."""
    header, stored = _read(io.BytesIO(clean_copy))
    return SavedScan(_values(stored, header), header.affine)


def position_of(affine: Affine) -> list[float]:
    """Return where a scan's grid sits in the head, as its record keeps it."""
    return [float(number) for number in affine[:3].ravel()]


def _read(file: BinaryIO) -> tuple[Header, Stored]:
    with _unpacked(file) as unpacked:
        header = read_header(unpacked.read(HEADER_BYTES))
        return header, _read_image(unpacked, header)


def fingerprint_of(values: npt.NDArray[np.float32], affine: Affine) -> str:
    """Return the same text for the same scan, however its file was packed."""
    position = np.round(affine, POSITION_DECIMALS) + 0.0  # Adding zero turns -0 into 0
    digest = hashlib.sha256(np.asarray(position, dtype="<f8").tobytes())
    digest.update(np.ascontiguousarray(values.T, dtype="<f4"))
    return digest.hexdigest()


@contextmanager
def _unpacked(file: BinaryIO) -> Iterator[Readable]:
    """Unpack the file as it is read, if it is compressed."""
    packed = file.read(len(GZIP_MARK)) == GZIP_MARK
    file.seek(0)
    if not packed:
        yield file
        return
    try:
        with gzip.GzipFile(fileobj=file) as unpacked:
            yield unpacked
    except (EOFError, gzip.BadGzipFile, zlib.error) as error:
        raise RefusedScanError(Refusal.DAMAGED) from error


def _read_image(file: Readable, header: Header) -> Stored:
    """Read the stored numbers, then the rest of the file, so a cut-off file is noticed."""
    image_bytes = int(np.prod(SIZE)) * header.dtype.itemsize
    notes = header.image_starts - HEADER_BYTES
    if notes + image_bytes > MAX_UNPACKED_BYTES:
        raise RefusedScanError(Refusal.TOO_LARGE)
    _skip(file, notes)
    image = file.read(image_bytes)
    if len(image) < image_bytes:
        raise RefusedScanError(Refusal.DAMAGED)
    _skip(file, MAX_UNPACKED_BYTES - header.image_starts - image_bytes)
    if file.read(1):
        raise RefusedScanError(Refusal.TOO_LARGE)
    return np.frombuffer(image, dtype=header.dtype).reshape(SIZE, order="F")


def _skip(file: Readable, length: int) -> None:
    """Read past part of the file without keeping it. A tiny file can unpack to a huge one."""
    while length > 0 and (piece := file.read(min(PIECE, length))):
        length -= len(piece)


def _values(stored: Stored, header: Header) -> npt.NDArray[np.float32]:
    """Return the brightness of every point, as the models will see it."""
    with np.errstate(over="ignore", invalid="ignore"):
        # Adding zero turns -0 into 0, so both give the same fingerprint.
        scaled = stored * header.slope + header.intercept + 0.0
        values = np.asarray(scaled, dtype=np.float32)
    if not np.isfinite(values).all():
        raise RefusedScanError(Refusal.DAMAGED)
    if values.min() == values.max():
        raise RefusedScanError(Refusal.BLANK)
    return values


def _write(clean_copy: Path, header: Header, stored: Stored) -> None:
    """Write the same numbers behind a new header. The compressed file carries no name or time."""
    with (
        clean_copy.open("wb") as file,
        gzip.GzipFile("", "wb", COMPRESSION, file, mtime=0) as packed,
    ):
        packed.write(header.clean)
        packed.write(stored.tobytes(order="F"))


def _draw_preview(values: npt.NDArray[np.float32]) -> bytes:
    """Draw the middle slice from below, as radiologists do: the patient's left is on our right."""
    middle = values[:, :, values.shape[2] // 2].T
    darkest, brightest = float(middle.min()), float(np.percentile(middle, BRIGHTEST_SHOWN))
    spread = brightest - darkest or 1.0
    shades = np.clip((middle - darkest) / spread, 0, 1) * 255
    picture = io.BytesIO()
    Image.fromarray(shades.astype(np.uint8)).save(picture, "PNG")
    return picture.getvalue()

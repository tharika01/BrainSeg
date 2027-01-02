"""Draw outlines on scans, for a person to look at."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageDraw

from brainseg.outlines.model import read_outline
from brainseg.paths import DATA
from brainseg.patients.table import PatientRow
from brainseg.scan_files.hospital_scans import (
    SCAN_ORDER,
    Outline,
    read_hospital_outline,
    read_scans,
)

REVIEW = DATA / "derived" / "review" / "outlines.png"
COLUMNS = 4
OURS_COLOR = (255, 80, 80)
HOSPITAL_COLOR = (80, 220, 120)

Picture = npt.NDArray[np.uint8]


def edge(shape: Outline) -> Outline:
    """Return the points of a flat shape that touch the outside."""
    padded = np.pad(shape, 1)
    inside = padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
    return shape & ~inside


def picture(patient: PatientRow) -> Picture:
    """Draw both outlines on the FLAIR slice that holds the most tumor."""
    flair = read_scans(patient).volumes[SCAN_ORDER.index("FLAIR")]
    ours, theirs = read_outline(patient), read_hospital_outline(patient)
    level = int((ours | theirs).sum(axis=(0, 1)).argmax())
    # The brightest 1% would otherwise leave the rest nearly black.
    brightness = np.clip(flair[:, :, level] / np.quantile(flair[flair > 0], 0.99), 0, 1)
    drawn = np.repeat((brightness * 255).astype(np.uint8)[:, :, None], 3, axis=2)
    drawn[edge(theirs[:, :, level])] = HOSPITAL_COLOR
    drawn[edge(ours[:, :, level])] = OURS_COLOR
    upright: Picture = drawn.transpose(1, 0, 2)
    return upright


def draw_review(chosen: Sequence[tuple[PatientRow, str]], path: Path = REVIEW) -> None:
    """Save one sheet of pictures: our outline in red, the hospital's in green."""
    pictures = [Image.fromarray(picture(patient)) for patient, _ in chosen]
    width, height = pictures[0].size
    rows = -(-len(chosen) // COLUMNS)
    sheet = Image.new("RGB", (COLUMNS * width, rows * height))
    draw = ImageDraw.Draw(sheet)
    for place, (drawn, (_, caption)) in enumerate(zip(pictures, chosen, strict=True)):
        corner = (place % COLUMNS * width, place // COLUMNS * height)
        sheet.paste(drawn, corner)
        draw.text((corner[0] + 4, corner[1] + 4), caption, fill="white")
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)

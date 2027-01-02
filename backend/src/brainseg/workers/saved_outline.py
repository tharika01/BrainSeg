"""Read the outline an analysis saved earlier, and make sure nothing happened to it."""

from uuid import UUID

import numpy as np

from brainseg.file_store.places import OUTLINE, outline_folder
from brainseg.file_store.store import FileStore
from brainseg.scan_files.hospital_scans import Outline
from brainseg.scan_files.intake import read_back
from brainseg.scan_files.refusals import RefusedScanError

# Scans have 1 mm points, so 1,000 of them make a milliliter.
POINTS_IN_ML = 1000


class UnusableOutlineError(Exception):
    """A saved outline is missing or damaged. Trying again can't help."""


def size_of(outline: Outline) -> float:
    """Return an outline's size in milliliters."""
    return int(np.count_nonzero(outline)) / POINTS_IN_ML


def read_saved_outline(
    files: FileStore, case_id: UUID, outline_id: UUID, volume_ml: float
) -> Outline:
    """Return an outline that still has the size on its record."""
    try:
        # An outline is a file like a scan's, so the same checks find the same damage.
        saved = read_back(files.read(f"{outline_folder(case_id, outline_id)}/{OUTLINE}"))
    except FileNotFoundError as error:
        raise UnusableOutlineError("The outline file is missing") from error
    except RefusedScanError as error:
        raise UnusableOutlineError("The outline file is damaged") from error
    outline: Outline = saved.values > 0
    if size_of(outline) != volume_ml:
        raise UnusableOutlineError("The outline file has changed since it was saved")
    return outline

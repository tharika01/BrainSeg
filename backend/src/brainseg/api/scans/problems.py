"""Find saved scans that can't be used together."""

from collections.abc import Sequence
from itertools import combinations, product
from typing import Literal

import numpy as np
from pydantic import BaseModel

from brainseg.database.records import ScanRecord, ScanType
from brainseg.scan_files.refusals import SIZE

# The models read the four scans point by point. Under half a point (our points are 1 mm apart),
# the same point in two files is still the same spot in the head. In our training data, all four
# scans of every patient sit in exactly the same place, so this only forgives rounding.
FARTHEST_APART_MM = 0.5
CORNERS = np.array([(*corner, 1) for corner in product(*((0, length - 1) for length in SIZE))])

SCAN_NAMES = {
    ScanType.T1: "T1",
    ScanType.T1_CONTRAST: "T1 with contrast",
    ScanType.T2: "T2",
    ScanType.FLAIR: "FLAIR",
}
HOW_TO_LINE_UP = "Use four from the same visit, prepared the same way."
PAIR = 2


class ScanProblem(BaseModel):
    """Something that keeps saved scans from being used together."""

    code: Literal["same_scan_twice", "scans_do_not_line_up"]
    scan_types: list[ScanType]
    message: str


def find_problems(scans: Sequence[ScanRecord]) -> list[ScanProblem]:
    """Say which of these scans don't belong together, and what to do about it."""
    return [*_same_scans(scans), *_out_of_line(scans)]


def _same_scans(scans: Sequence[ScanRecord]) -> list[ScanProblem]:
    alike: dict[str, list[ScanType]] = {}
    for scan in scans:
        alike.setdefault(scan.fingerprint, []).append(ScanType(scan.scan_type))
    return [
        ScanProblem(
            code="same_scan_twice",
            scan_types=kinds,
            message=f"{_list_names(kinds)} are the same scan. "
            f"Replace {'one of them' if len(kinds) == PAIR else 'all but one of them'}.",
        )
        for kinds in alike.values()
        if len(kinds) >= PAIR
    ]


def _out_of_line(scans: Sequence[ScanRecord]) -> list[ScanProblem]:
    if _all_line_up(scans):
        return []
    # One scan is to blame only if the rest agree without it, and that is true of no other scan.
    # Of two scans, either could be the wrong one.
    suspects = [scan for scan in scans if _all_line_up([other for other in scans if other != scan])]
    if len(suspects) == 1:
        kinds = [ScanType(suspects[0].scan_type)]
        what = "doesn't line up with your other scans"
    else:
        kinds = [ScanType(scan.scan_type) for scan in scans]
        what = "don't line up with each other"
    message = f"{_list_names(kinds)} {what}. {HOW_TO_LINE_UP}"
    return [ScanProblem(code="scans_do_not_line_up", scan_types=kinds, message=message)]


def _all_line_up(scans: Sequence[ScanRecord]) -> bool:
    return all(_line_up(one, other) for one, other in combinations(scans, 2))


def _line_up(one: ScanRecord, other: ScanRecord) -> bool:
    """Compare where the corners of two scans sit. Every other point lies between them."""
    difference = np.subtract(one.position, other.position).reshape(3, 4)
    distances = np.linalg.norm(CORNERS @ difference.T, axis=1)
    return bool(distances.max() < FARTHEST_APART_MM)


def _list_names(kinds: Sequence[ScanType]) -> str:
    """Return "T1, T2 and FLAIR"."""
    *first, last = [SCAN_NAMES[kind] for kind in kinds]
    return f"{', '.join(first)} and {last}" if first else last

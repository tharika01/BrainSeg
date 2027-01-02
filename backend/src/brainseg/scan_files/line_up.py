"""Say whether scans sit in the same place in the head."""

from collections.abc import Sequence
from itertools import combinations, product

import numpy as np

from brainseg.scan_files.refusals import SIZE

# The models read the four scans point by point. Under half a point (our points are 1 mm apart),
# the same point in two files is still the same spot in the head. In our training data, all four
# scans of every patient sit in exactly the same place, so this only forgives rounding.
FARTHEST_APART_MM = 0.5
CORNERS = np.array([(*corner, 1) for corner in product(*((0, length - 1) for length in SIZE))])

# Where a scan's grid sits in the head: three rows of four numbers, in millimetres.
Position = Sequence[float]


def all_line_up(positions: Sequence[Position]) -> bool:
    """Say whether every scan's points fall on the same spots as every other's."""
    return all(_line_up(one, other) for one, other in combinations(positions, 2))


def _line_up(one: Position, other: Position) -> bool:
    """Compare where the corners of two scans sit. Every other point lies between them."""
    difference = np.subtract(one, other).reshape(3, 4)
    distances = np.linalg.norm(CORNERS @ difference.T, axis=1)
    return bool(distances.max() < FARTHEST_APART_MM)

"""Whether scans share one grid."""

import numpy as np
import pytest

from brainseg.scan_files.line_up import all_line_up
from tests.helpers.made_up_scans import AFFINE


def position(moved: float) -> list[float]:
    place = AFFINE[:3].copy()
    place[0, 3] += moved
    return [float(x) for x in np.ravel(place)]


@pytest.mark.parametrize(("moved", "lines_up"), [(0, True), (0.0001, True), (3, False)])
def test_scans_line_up_only_when_they_are_in_the_same_place(moved: float, lines_up: bool) -> None:  # noqa: FBT001 (a table of cases)
    places = [position(0), position(0), position(0), position(moved)]
    assert all_line_up(places) is lines_up

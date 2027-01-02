"""Which of a case's scans are named as the problem."""

import numpy as np
import pytest

from brainseg.api.scans.problems import find_problems
from brainseg.database.records import ScanRecord, ScanType
from tests.helpers.made_up_scans import AFFINE

T1, T1_CONTRAST, T2, FLAIR = ScanType


def scan(
    kind: ScanType, *, moved: float = 0, fingerprint: str = "", stretch: float = 0
) -> ScanRecord:
    """Return a scan some millimetres to one side, with its points a little farther apart."""
    position = AFFINE[:3].copy()
    position[0, 3] += moved
    position[1, 1] -= stretch
    return ScanRecord(
        scan_type=kind,
        fingerprint=fingerprint or kind,
        position=[float(x) for x in np.ravel(position)],
    )


@pytest.mark.parametrize(
    ("moved", "named"),
    [
        pytest.param([0, 0, 0, 0], None, id="all together"),
        pytest.param([0, 0, 0.4, 0], None, id="less than half a point apart"),
        pytest.param([0, 0, 0.5, 0], [T2], id="exactly half a point apart"),
        pytest.param([0, 0, 0.6, 0], [T2], id="more than half a point apart"),
        pytest.param([9, 0, 0, 0], [T1], id="the first is the odd one out"),
        pytest.param([0, 0, 9, 9], [T1, T1_CONTRAST, T2, FLAIR], id="two against two"),
        pytest.param(
            [0, 0, 5, 9], [T1, T1_CONTRAST, T2, FLAIR], id="two that agree, two that don't"
        ),
        pytest.param([0, 5, 9, 14], [T1, T1_CONTRAST, T2, FLAIR], id="all apart"),
        pytest.param([0, 0.3, 0.6], [T1, T1_CONTRAST, T2], id="a chain with no clear odd one"),
        pytest.param([0], None, id="only one scan"),
        pytest.param([], None, id="no scans"),
    ],
)
def test_names_the_odd_one_out_or_everyone(
    moved: list[float], named: list[ScanType] | None
) -> None:
    kinds = list(ScanType)[: len(moved)]
    problems = find_problems([scan(kind, moved=x) for kind, x in zip(kinds, moved, strict=True)])
    assert [problem.scan_types for problem in problems] == ([named] if named else [])
    assert all(problem.code == "scans_do_not_line_up" for problem in problems)


def test_a_scan_out_of_line_is_called_by_the_name_on_its_row() -> None:
    (problem,) = find_problems([scan(T1), scan(T1_CONTRAST, moved=9), scan(T2), scan(FLAIR)])
    assert problem.message == (
        "T1 with contrast doesn't line up with your other scans. "
        "Use four from the same visit, prepared the same way."
    )


def test_small_differences_in_spacing_add_up_across_the_head() -> None:
    assert find_problems([scan(T1), scan(T2, stretch=0.001)]) == []
    assert find_problems([scan(T1), scan(T2, stretch=0.01)])


def test_three_copies_are_one_problem() -> None:
    (problem,) = find_problems(
        [scan(T1, fingerprint="a"), scan(T2, fingerprint="a"), scan(FLAIR, fingerprint="a")]
    )
    assert problem.scan_types == [T1, T2, FLAIR]
    assert problem.message == "T1, T2 and FLAIR are the same scan. Replace all but one of them."


def test_two_pairs_are_two_problems() -> None:
    pairs = zip(ScanType, "abab", strict=True)
    problems = find_problems([scan(kind, fingerprint=fingerprint) for kind, fingerprint in pairs])
    assert [problem.scan_types for problem in problems] == [[T1, T2], [T1_CONTRAST, FLAIR]]


def test_both_kinds_of_problem_are_reported() -> None:
    scans = [scan(T1, fingerprint="a"), scan(T2, fingerprint="a"), scan(FLAIR, moved=9)]
    assert [(problem.code, problem.scan_types) for problem in find_problems(scans)] == [
        ("same_scan_twice", [T1, T2]),
        ("scans_do_not_line_up", [FLAIR]),
    ]

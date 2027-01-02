"""Scans that were saved but can't be used together."""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.api.scans.problems import find_problems
from brainseg.database.connection import Database
from brainseg.database.records import ScanRecord, ScanType
from tests.cases.conftest import Story
from tests.cases.uploading import add, good_scan, saved_scans
from tests.scans.made_up import AFFINE, ball, packed, scan_bytes

scenarios("scans_together.feature")

T1, T1_CONTRAST, T2, FLAIR = ScanType


def add_scan(api: TestClient, story: Story, scan_type: str, content: bytes) -> None:
    assert add(api, story.case_id, scan_type, content).status_code == 200


@given("I added a T2 scan that lines up")
def add_t2(api: TestClient, story: Story) -> None:
    add_scan(api, story, "t2", good_scan(2))


@given("I added a FLAIR scan that sits somewhere else")
@when("I add a FLAIR scan that sits somewhere else")
def add_moved(api: TestClient, story: Story) -> None:
    moved = AFFINE.copy()
    moved[0, 3] = 12
    add_scan(api, story, "flair", scan_bytes(ball(3), moved))


@given("I added the same scan as T2, compressed differently")
@when("I add the same scan as T2, compressed differently")
def add_again(api: TestClient, story: Story) -> None:
    add_scan(api, story, "t2", packed(scan_bytes(ball()), name="another name.nii", level=6))


@when("I replace the FLAIR scan with one that lines up")
def replace_flair(api: TestClient, story: Story) -> None:
    add_scan(api, story, "flair", good_scan(3))


@when("I remove the T2 scan")
def remove_t2(api: TestClient, story: Story) -> None:
    assert api.delete(f"/api/cases/{story.case_id}/scans/t2").status_code == 204


@then(parsers.parse('the case says "{message}"'))
def says(api: TestClient, story: Story, message: str) -> None:
    problems = api.get(f"/api/cases/{story.case_id}").json()["scan_problems"]
    assert [problem["message"] for problem in problems] == [message]


@then("the case has no problems")
def no_problems(api: TestClient, story: Story) -> None:
    assert api.get(f"/api/cases/{story.case_id}").json()["scan_problems"] == []


@then(parsers.parse("all {number:d} scans are kept"))
def all_kept(db: Database, number: int) -> None:
    assert len(saved_scans(db)) == number


def scan(kind: ScanType, *, moved: float = 0, values: str = "", stretch: float = 0) -> ScanRecord:
    """Return a scan some millimetres to one side, with its points a little farther apart."""
    position = AFFINE[:3].copy()
    position[0, 3] += moved
    position[1, 1] -= stretch
    return ScanRecord(
        scan_type=kind, fingerprint=values or kind, position=[float(x) for x in np.ravel(position)]
    )


@pytest.mark.parametrize(
    ("moved", "named"),
    [
        pytest.param([0, 0, 0, 0], None, id="all together"),
        pytest.param([0, 0, 0.4, 0], None, id="less than half a point apart"),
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


def test_small_differences_in_spacing_add_up_across_the_head() -> None:
    assert find_problems([scan(T1), scan(T2, stretch=0.001)]) == []
    assert find_problems([scan(T1), scan(T2, stretch=0.01)])


def test_three_copies_are_one_problem() -> None:
    (problem,) = find_problems(
        [scan(T1, values="a"), scan(T2, values="a"), scan(FLAIR, values="a")]
    )
    assert problem.scan_types == [T1, T2, FLAIR]
    assert problem.message == "T1, T2 and FLAIR are the same scan. Replace all but one of them."


def test_two_pairs_are_two_problems() -> None:
    pairs = zip(ScanType, "abab", strict=True)
    problems = find_problems([scan(kind, values=values) for kind, values in pairs])
    assert [problem.scan_types for problem in problems] == [[T1, T2], [T1_CONTRAST, FLAIR]]


def test_both_kinds_of_problem_are_reported() -> None:
    scans = [scan(T1, values="a"), scan(T2, values="a"), scan(FLAIR, moved=9)]
    assert [(problem.code, problem.scan_types) for problem in find_problems(scans)] == [
        ("same_scan_twice", [T1, T2]),
        ("scans_do_not_line_up", [FLAIR]),
    ]

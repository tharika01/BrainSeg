import re
from pathlib import Path

import pytest

from brainseg.tools import design_models
from brainseg.tools.design_models import Check, CheckerError, find_checks, problem_with

HOLDS = "Model checking completed. No error has been found."
DESIGNED = Check("Scans")
UNLOCKED = Check("Scans", "LockCase", "ScansNeverChange")


def test_every_protection_is_turned_off_once() -> None:
    checks = list(find_checks())

    assert [check.model for check in checks if check.without is None] == [
        "Analysis",
        "Cases",
        "Scans",
    ]
    for name in ("Analysis", "Cases", "Scans"):
        settings = (design_models.MODELS / f"{name}.cfg").read_text()
        protections = re.findall(r"(\w+) = TRUE", settings)
        assert [check.without for check in checks if check.model == name] == [None, *protections]


def test_rules_that_must_break_are_rules_the_model_checks() -> None:
    for check in find_checks():
        if check.must_break:
            rules = (design_models.MODELS / f"{check.model}.cfg").read_text().split("INVARIANTS")[1]
            assert check.must_break in rules.split()


@pytest.mark.parametrize(
    ("check", "output"),
    [
        (DESIGNED, HOLDS),
        (UNLOCKED, "Error: Invariant ScansNeverChange is violated."),
        (UNLOCKED, "Error: Action property ScansNeverChange is violated."),
        (UNLOCKED, "Error: Temporal property ScansNeverChange was violated."),
    ],
)
def test_checks_that_went_as_they_should(check: Check, output: str) -> None:
    assert problem_with(check, output) is None


@pytest.mark.parametrize(
    ("check", "output", "problem"),
    [
        (DESIGNED, "Error: Invariant Kept is violated.", "the design breaks Kept"),
        (UNLOCKED, HOLDS, "ScansNeverChange should break, but nothing did"),
        (UNLOCKED, "Invariant Kept is violated.", "ScansNeverChange should break, but Kept did"),
        (DESIGNED, "***Parse Error***", "TLC could not finish"),
        (UNLOCKED, "", "TLC could not finish"),
    ],
)
def test_checks_that_went_wrong(check: Check, output: str, problem: str) -> None:
    assert problem_with(check, output) == problem


def test_a_different_checker_is_refused_and_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def download(_: str, to: Path) -> None:
        to.write_bytes(b"not the real TLC")

    monkeypatch.setattr("urllib.request.urlretrieve", download)
    checker = tmp_path / "tools/tla2tools.jar"

    with pytest.raises(CheckerError):
        design_models.fetch_checker(checker)
    assert not checker.exists()

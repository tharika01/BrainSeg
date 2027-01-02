"""The rule that turns two answers into one result, from ADR 0004."""

import pytest

from brainseg.database.records import Result
from brainseg.releases.decision import TUMOR_TYPES, Decision, Rule, decide
from tests.helpers.working import sure

GLIO, ASTRO, OLIGO = TUMOR_TYPES
RULE = Rule(cutoffs={GLIO: 0.6, ASTRO: 0.8}, size_limit_ml=8.3)


@pytest.mark.parametrize(
    ("radiomics", "densenet", "volume_ml", "expected"),
    [
        (sure(GLIO, 0.9), sure(GLIO, 0.7), 42, Decision(GLIO, 0.7)),
        (sure(GLIO, 0.7), sure(GLIO, 0.9), 42, Decision(GLIO, 0.7)),
        (sure(ASTRO, 0.9), sure(ASTRO, 0.9), 42, Decision(ASTRO, 0.9)),
        # Exactly at the cutoff, and exactly at the size limit.
        (sure(GLIO, 0.6), sure(GLIO, 0.6), 8.3, Decision(GLIO, 0.6)),
    ],
)
def test_a_type_is_named_with_the_lower_confidence(
    radiomics: dict[Result, float],
    densenet: dict[Result, float],
    volume_ml: float,
    expected: Decision,
) -> None:
    assert decide(radiomics, densenet, volume_ml, RULE) == expected


@pytest.mark.parametrize(
    ("radiomics", "densenet", "volume_ml", "reason"),
    [
        (sure(GLIO, 0.99), sure(ASTRO, 0.99), 42, "models_disagree"),
        (sure(GLIO, 0.99), sure(GLIO, 0.59), 42, "not_sure_enough"),
        # Each type has its own cutoff. This would be enough for a glioblastoma.
        (sure(ASTRO, 0.7), sure(ASTRO, 0.7), 42, "not_sure_enough"),
        # A release with no cutoff for a type never names it.
        (sure(OLIGO, 0.99), sure(OLIGO, 0.99), 42, "not_sure_enough"),
        # Size comes before everything the models say.
        (sure(GLIO, 0.99), sure(GLIO, 0.99), 8.2, "too_small"),
        (sure(GLIO, 0.99), sure(ASTRO, 0.99), 8.2, "too_small"),
    ],
)
def test_weak_evidence_is_uncertain_and_says_why(
    radiomics: dict[Result, float], densenet: dict[Result, float], volume_ml: float, reason: str
) -> None:
    decision = decide(radiomics, densenet, volume_ml, RULE)
    assert (decision.result, decision.confidence) == ("uncertain", None)
    assert decision.uncertain_because == reason


def test_a_broken_answer_never_names_a_type() -> None:
    broken = dict.fromkeys(TUMOR_TYPES, float("nan"))
    with pytest.raises(ValueError, match="isn't a number"):
        decide(broken, broken, 42, RULE)

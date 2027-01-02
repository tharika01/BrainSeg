"""The words behind a result. Models decide, and words only reword."""

import re

import pytest

from brainseg.database.records import Result, UncertainReason
from brainseg.releases.decision import TUMOR_TYPES, Decision
from brainseg.workers.explanation import explain

EVERY_DECISION = [
    *(Decision(kind, confidence=0.82) for kind in TUMOR_TYPES),
    *(Decision(Result.UNCERTAIN, uncertain_because=reason) for reason in UncertainReason),
]


@pytest.mark.parametrize("decision", EVERY_DECISION, ids=str)
@pytest.mark.parametrize(
    ("volume_ml", "size"), [(41.96, "42"), (42.5, "43"), (5.0, "5"), (1.0, "1")]
)
def test_an_explanation_holds_no_number_missing_from_the_result(
    decision: Decision, volume_ml: float, size: str
) -> None:
    numbers = re.findall(r"\d[\d.,]*", explain(decision, volume_ml))
    assert set(numbers) <= {size}


@pytest.mark.parametrize("reason", UncertainReason)
def test_an_uncertain_result_still_gives_the_size(reason: UncertainReason) -> None:
    decision = Decision(Result.UNCERTAIN, uncertain_because=reason)
    assert "a tumor, about 42 ml in size. " in explain(decision, 42.4)
    assert "a tumor, less than 1 ml in size. " in explain(decision, 0.3)


def test_each_kind_of_result_has_words_of_its_own() -> None:
    assert len({explain(decision, 42) for decision in EVERY_DECISION}) == len(EVERY_DECISION)

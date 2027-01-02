"""Put a result into words. Every sentence is fixed: the models decide, and these only reword it."""

import math

from brainseg.database.records import Result, UncertainReason
from brainseg.releases.decision import Decision

MOST_LIKE = {
    Result.GLIOBLASTOMA: "a glioblastoma",
    Result.ASTROCYTOMA: "an astrocytoma",
    Result.OLIGODENDROGLIOMA: "an oligodendroglioma",
}
WHY_UNCERTAIN = {
    UncertainReason.MODELS_DISAGREE: (
        "Our two models each point to a different type, so we aren't naming one."
    ),
    UncertainReason.NOT_SURE_ENOUGH: (
        "Our two models point to the same type, but they aren't sure enough, "
        "so we aren't naming it."
    ),
    UncertainReason.TOO_SMALL: (
        "That's smaller than any tumor our models learned from, "
        "so we can't trust them to name its type."
    ),
}


def explain(decision: Decision, volume_ml: float) -> str:
    """Return the explanation of a result that has an outline."""
    if decision.uncertain_because:
        return (
            f"We found an area that looks like a tumor, {_size(volume_ml)} in size. "
            f"{WHY_UNCERTAIN[decision.uncertain_because]}"
        )
    return (
        "We found an area that looks like a tumor. "
        f"Its pattern on the four scans is most like {MOST_LIKE[decision.result]}."
    )


def _size(volume_ml: float) -> str:
    """Say a size as the website does. Python would round 42.5 down, and the page rounds it up."""
    return "less than 1 ml" if volume_ml < 1 else f"about {math.floor(volume_ml + 0.5)} ml"

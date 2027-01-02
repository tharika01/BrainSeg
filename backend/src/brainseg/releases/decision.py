"""Turn two models' answers into one result, or "Uncertain". The reasons are in ADR 0004."""

import math
from collections.abc import Mapping
from dataclasses import dataclass

from brainseg.database.records import Result, UncertainReason

TUMOR_TYPES = (Result.GLIOBLASTOMA, Result.ASTROCYTOMA, Result.OLIGODENDROGLIOMA)

# How sure one model is of each type, from 0 to 1, after the release's adjustment.
type Confidences = Mapping[Result, float]


@dataclass(frozen=True)
class Rule:
    """What one release asks for before it names a type. It is measured once and never changes."""

    # The lowest confidence that names each type. A type left out is never named, because its
    # answers weren't right often enough at any confidence.
    cutoffs: Mapping[Result, float]
    # The smallest tumor the models learned from.
    size_limit_ml: float


@dataclass(frozen=True)
class Decision:
    """One result. It has a confidence if it names a type, and a reason if it doesn't."""

    result: Result
    confidence: float | None = None
    uncertain_because: UncertainReason | None = None


def decide(radiomics: Confidences, densenet: Confidences, volume_ml: float, rule: Rule) -> Decision:
    """Name a type only if the tumor is large enough, both models agree and both are sure."""
    # A broken answer compares as neither below nor above a cutoff, so it could pass as sure.
    if not all(map(math.isfinite, [*radiomics.values(), *densenet.values()])):
        raise ValueError("A model's answer isn't a number")
    # Size comes first: about a tumor this small, even two sure models can't be trusted.
    if volume_ml < rule.size_limit_ml:
        return _uncertain(UncertainReason.TOO_SMALL)
    named = _likeliest(radiomics)
    if _likeliest(densenet) != named:
        return _uncertain(UncertainReason.MODELS_DISAGREE)
    confidence = min(radiomics[named], densenet[named])
    cutoff = rule.cutoffs.get(named)
    if cutoff is None or confidence < cutoff:
        return _uncertain(UncertainReason.NOT_SURE_ENOUGH)
    return Decision(named, confidence=confidence)


def _likeliest(answer: Confidences) -> Result:
    return max(TUMOR_TYPES, key=lambda kind: answer[kind])


def _uncertain(reason: UncertainReason) -> Decision:
    return Decision(Result.UNCERTAIN, uncertain_because=reason)

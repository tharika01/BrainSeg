"""Score held-back answers, with a likely range for every score."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from brainseg.classify.scoring.answers import TYPES, Answers, Numbers

REDRAWS = 10_000
# The middle 95% of the redrawn scores.
RANGE = (0.025, 0.975)

Flags = npt.NDArray[np.bool_]


@dataclass(frozen=True)
class Score:
    """A score, and the range it would likely fall in with other patients like these."""

    value: float
    low: float
    high: float

    def __str__(self) -> str:
        """Write the score and its range as percentages."""
        return f"{self.value:.0%} ({self.low:.0%} to {self.high:.0%})"


def _redraw(values: Numbers, rng: np.random.Generator) -> Numbers:
    """Average many random redraws of these patients, to see how much luck matters."""
    chosen = rng.integers(len(values), size=(REDRAWS, len(values)))
    averages: Numbers = values[chosen].mean(axis=1)
    return averages


def _average_over_types(values: Numbers, truth: npt.NDArray[np.int64]) -> Score:
    # Patients are redrawn within each type, so every redraw keeps the same number of each.
    rng = np.random.default_rng(0)
    present = [place for place in range(len(TYPES)) if (truth == place).any()]
    redrawn = np.mean([_redraw(values[truth == place], rng) for place in present], axis=0)
    value = float(np.mean([values[truth == place].mean() for place in present]))
    low, high = np.quantile(redrawn, RANGE)
    return Score(value, float(low), float(high))


def balanced_accuracy(answers: Answers) -> Score:
    """Return the share found correctly for each type, averaged over the types."""
    right = (answers.named == answers.truth).astype(float)
    return _average_over_types(right, answers.truth)


def improvement(new: Answers, old: Answers) -> Score:
    """Return how much balanced accuracy one model gains over another on the same patients."""
    if new.patients != old.patients:
        raise ValueError("Models can only be compared on the same patients")
    gain = (new.named == new.truth).astype(float) - (old.named == old.truth)
    return _average_over_types(gain, new.truth)


def share_found(answers: Answers) -> dict[str, Score]:
    """Return the share of each type named correctly."""
    found = {}
    for place, tumor_type in enumerate(TYPES):
        members = answers.truth == place
        if members.any():
            found[str(tumor_type)] = _share(answers.named[members] == place)
    return found


def _share(right: Flags) -> Score:
    # Wilson's range. Unlike redrawing, it stays honest when all or none are right.
    n, share, z = len(right), float(right.mean()), 1.96
    middle = (share + z**2 / (2 * n)) / (1 + z**2 / n)
    spread = z / (1 + z**2 / n) * np.sqrt(share * (1 - share) / n + z**2 / (4 * n**2))
    return Score(share, max(0.0, float(middle - spread)), min(1.0, float(middle + spread)))


def only(answers: Answers, keep: Sequence[bool] | Flags) -> Answers:
    """Return the answers for some of the patients."""
    patients = [p for p, kept in zip(answers.patients, keep, strict=True) if kept]
    return Answers(patients, answers.confidence[np.asarray(keep)])


def at_hospital(answers: Answers, hospital: str) -> Answers:
    """Return the answers for one hospital's patients."""
    return only(answers, np.array([p.hospital == hospital for p in answers.patients]))


def all_scores(answers: Answers) -> dict[str, Score]:
    """Return every score we report, for everyone and for each hospital."""
    groups = {"all": answers}
    groups |= {name: at_hospital(answers, name) for name in ("UCSF", "UTSW")}
    scores = {}
    for name, group in groups.items():
        if group.patients:
            scores[f"{name} balanced accuracy"] = balanced_accuracy(group)
            found = share_found(group)
            scores |= {f"{name} {tumor_type}": score for tumor_type, score in found.items()}
    return scores

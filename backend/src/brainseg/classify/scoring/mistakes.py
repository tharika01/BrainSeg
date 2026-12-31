"""Draw a model's most confident mistakes. Run with `make review-mistakes`."""

import logging

import numpy as np

from brainseg.classify.radiomics.train import EXPERIMENT
from brainseg.classify.scoring.answers import ANSWERS, TYPES, Answers, read_answers
from brainseg.classify.scoring.tracking import latest_run
from brainseg.outlines.review import draw_review
from brainseg.paths import DATA
from brainseg.patients.table import PatientRow, read_table

SHEET = DATA / "derived" / "review" / "mistakes.png"
SHOWN = 12

log = logging.getLogger(__name__)


def most_confident_mistakes(answers: Answers, number: int) -> list[tuple[PatientRow, str]]:
    """Return the wrong answers given with the most confidence, each with a caption."""
    stated = answers.confidence.max(axis=1)
    wrong = np.flatnonzero(answers.named != answers.truth)
    worst = wrong[np.argsort(-stated[wrong])][:number]
    chosen = []
    for i in worst:
        patient, named = answers.patients[i], TYPES[answers.named[i]]
        chosen.append((patient, f"{patient.tumor_type}, named\n{named} at {stated[i]:.0%}"))
    return chosen


def main() -> None:
    """Draw the newest logistic regression's most confident mistakes."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run_id = latest_run(EXPERIMENT, "logistic regression")
    answers = read_answers(ANSWERS / f"{run_id}.csv", read_table())
    draw_review(most_confident_mistakes(answers, SHOWN), SHEET)
    log.info("Look at %s", SHEET)


if __name__ == "__main__":
    main()

"""Train on one hospital and test on the other. Run with `make hospital-check`."""

import logging
from collections.abc import Callable
from functools import partial

import numpy as np

from brainseg.classify.networks.network import Settings
from brainseg.classify.networks.train import NETWORKS, Trainer, load_trainer
from brainseg.classify.radiomics.measure import read_measurements
from brainseg.classify.radiomics.model import train_logistic
from brainseg.classify.scoring.answers import Answers, Numbers, type_places
from brainseg.classify.scoring.scores import Flags, all_scores, only
from brainseg.classify.scoring.tracking import HOSPITAL_CHECK, record_answers, tracked_run
from brainseg.patients.hospitals import Hospital

EXPERIMENT = "006-hospital-check"

log = logging.getLogger(__name__)

# Trains on everyone not held back, and answers for those who are.
AnswerFor = Callable[[Flags], Numbers]


def check_hospitals(name: str, trainer: Trainer, answer_for: AnswerFor) -> None:
    """Test a model on each hospital after training it only on the other."""
    hospitals = np.array([patient.hospital for patient in trainer.patients])
    for tested in Hospital:
        held_back = hospitals == tested
        settings = {
            "model": name,
            "tested on": tested,
            "training patients": int((~held_back).sum()),
        }
        with tracked_run(EXPERIMENT, f"{name}, tested on {tested}", settings) as run_id:
            confidence = answer_for(held_back)
            patients = only(Answers(trainer.patients, np.empty((len(held_back), 3))), held_back)
            answers = Answers(patients.patients, confidence)
            record_answers(answers, run_id, kind=HOSPITAL_CHECK)
        log.info("\n%s, tested on %s", name, tested)
        for score_name, score in all_scores(answers).items():
            if score_name.startswith("all"):
                log.info("  %s: %s", score_name, score)


def main() -> None:
    """Run the check for radiomics and both networks."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    trainer = load_trainer()
    measured, measurements = read_measurements(trainer.patients)
    if measured != trainer.patients:
        raise ValueError("Radiomics and the networks must be checked on the same patients")
    types = type_places(trainer.patients)

    def radiomics(held_back: Flags) -> Numbers:
        model = train_logistic(measurements[~held_back], types[~held_back])
        return model.predict_proba(measurements[held_back])

    def network(settings: Settings, held_back: Flags) -> Numbers:
        return trainer.train(settings, held_back).confidence

    check_hospitals("logistic regression", trainer, radiomics)
    for name in NETWORKS:
        check_hospitals(name, trainer, partial(network, Settings(name)))


if __name__ == "__main__":
    main()

"""Name a type from radiomics measurements, with logistic regression or boosted trees."""

from collections.abc import Callable
from typing import Protocol

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from brainseg.classify.scoring.answers import TYPES, Answers, Numbers, Places, type_places
from brainseg.patients.split import FOLDS
from brainseg.patients.table import PatientRow

# How strongly the model is held back from following its training patients too closely.
RESTRAINT = (1, 10, 30, 100, 300, 1000, 3000, 10000)


class Classifier(Protocol):
    """A trained model that gives its confidence in each type."""

    def predict_proba(self, measurements: Numbers, /) -> Numbers:
        """Return one row per patient and one column per type."""
        ...


Train = Callable[[Numbers, Places], Classifier]


def train_logistic(measurements: Numbers, types: Places, seed: int = 0) -> Classifier:
    """Fit logistic regression, choosing its restraint inside the training patients only."""
    # "balanced" makes a mistake on a rare type cost more, in proportion to its rarity.
    model = make_pipeline(
        StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000)
    )
    inner = StratifiedKFold(5, shuffle=True, random_state=seed)
    search = GridSearchCV(
        model,
        {"logisticregression__alpha": RESTRAINT},
        scoring="balanced_accuracy",
        cv=inner,
    )
    best: Classifier = search.fit(measurements, types).best_estimator_
    return best


def train_trees(measurements: Numbers, types: Places, seed: int = 0) -> Classifier:
    """Fit boosted trees, choosing their settings inside the training patients only."""
    model = HistGradientBoostingClassifier(
        class_weight="balanced", max_iter=150, random_state=seed, early_stopping=False
    )
    inner = StratifiedKFold(5, shuffle=True, random_state=seed)
    settings = {"learning_rate": [0.03, 0.1], "max_leaf_nodes": [4, 8]}
    search = GridSearchCV(model, settings, scoring="balanced_accuracy", cv=inner)
    best: Classifier = search.fit(measurements, types).best_estimator_
    return best


def cross_validate(
    patients: list[PatientRow], measurements: Numbers, train: Train
) -> tuple[Answers, list[Classifier]]:
    """Train five times, each time answering for the fold that was held back."""
    types = type_places(patients)
    folds = np.array([patient.fold for patient in patients])
    confidence = np.full((len(patients), len(TYPES)), np.nan)
    models = []
    for fold in range(FOLDS):
        held_back = folds == fold
        model = train(measurements[~held_back], types[~held_back])
        confidence[held_back] = model.predict_proba(measurements[held_back])
        models.append(model)
    return Answers(patients, confidence), models

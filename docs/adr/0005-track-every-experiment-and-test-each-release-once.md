# Track every experiment and test each release once

## Problem

Finding a good model will take many experiments. If only good results are kept, we cannot see what was tried, what failed or whether we are improving. If the final test set is consulted along the way, we will slowly pick whatever happens to suit those patients, and its score will stop meaning anything.

## Decision

- **Every experiment has a numbered folder** in [`experiments/`](../../experiments/README.md), good or bad. One file says what was done and why, another what was found.
- **Every training run is saved in MLflow** with its trained models, settings, scores for each type and hospital, code version and data version. Runs are compared on the development set only.
- **A release** is one numbered set of everything behind a result: outline model, radiomics model, five network copies, confidence adjustment, cutoffs and [size limit](0004-say-uncertain-when-evidence-is-weak.md).
- **The final test set is opened once for each release.** Every opening is recorded, and the result is published even when it is disappointing. We never adjust a release and test it again.
- **The backend uses the release marked "in use".** Only the owner moves that mark, after the final test. Every result stores its release number.
- **Postgres holds the mark, and nothing else does.** MLflow keeps the releases and their final tests. Starting an analysis can then read the mark and save the work in one database step, as [ADR 0008](0008-analyze-a-case.md) explains.

**What we will build:** experiment tracking inside every training program, a step that assembles a release, and a final test command that refuses a release it has already tested.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Save only the best model | Failed experiments get repeated, and progress cannot be shown. |
| Score every experiment on the final test set | The more often it guides a choice, the less it tells us about new patients. |
| Never reuse the final test set | A later release could not be compared with an earlier one on the same patients. |
| Keep the mark in MLflow | Starting an analysis would depend on two systems. The mark could move between reading it and saving the analysis. |
| Version each model separately | Models that were never tested together could end up in use together. |
| Written notes and a spreadsheet only | Links between a model, its data and its code are easily lost. |
| MLflow only | It records settings and scores well, but not why we tried something or what we concluded. |
| A hosted tracking service | It adds an account and sends project data to a third party. MLflow is free, open source and runs locally. |

## How we will verify it

- An integration test that a small training run saves its models, settings, scores, code version and data version, and that the models can be loaded again.
- A test that a failed run is kept and marked as failed.
- Review of each pull request that trains a model: its experiment folder is complete and names its MLflow runs.
- A test that the final test command refuses a second attempt and records the first.
- A test that a release without its final test can't be marked "in use".
- A test that the backend loads the release marked "in use", and that its results carry that release number.
- A test that no scan, patient table or patient identifier is sent to MLflow.

## Consequences

- The only cost is disk space: about 0.7 GB for five ResNet-18 copies and 0.2 GB for five DenseNet-121 copies. We save each copy's final weights, not every step.
- MLflow's records live in `data/`, outside Git, on one computer. They need a backup, and runs on another computer have to be brought together.
- Several releases tested on the same patients still make the final test set a little less independent each time. The record of openings shows how often.

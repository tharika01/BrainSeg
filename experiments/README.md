# Experiments

One folder for each question we tested, including the ones that didn't work.

| # | Question | Answer | Status |
|---|---|---|---|
| [001](001-monai-outline-check/experiment.md) | Can we trust MONAI's tumor outline? | The whole tumor, yes. Its inner regions, no. | [Finished](001-monai-outline-check/results.md) |
| [002](002-utsw-skull-removal/experiment.md) | Which UTSW skull-removal version should we use? | Both, combined. | [Finished](002-utsw-skull-removal/results.md) |
| [003](003-outlines-for-everyone/experiment.md) | Does MONAI's outline hold for every patient? | Yes for most. About 1 in 20 is poor. | [Finished](003-outlines-for-everyone/results.md) |
| [004](004-radiomics-first-model/experiment.md) | How well do tumor measurements name the type? | 69% balanced accuracy. Weak on oligodendroglioma. | [Finished](004-radiomics-first-model/results.md) |
| [005](005-two-networks/experiment.md) | Do image networks beat tumor measurements? | No. DenseNet-121 comes level at 67%, and clearly beats ResNet-18. | [Finished](005-two-networks/results.md) |
| [006](006-hospital-check/experiment.md) | Do the models work at a hospital they never saw? | Partly. Astrocytoma and oligodendroglioma get confused. | [Finished](006-hospital-check/results.md) |

## What's in a folder

| File | What it holds |
|---|---|
| `experiment.md` | What we did and why, with the expected result written before running |
| `results.md` | What we found, what went wrong and what we do next |
| Scripts | Only when the experiment needs code of its own. Code the app or training uses goes in `backend/` |

## Add an experiment

1. Copy `_template/` to the next number and a short name, such as `005-two-networks`.
2. Fill in `experiment.md` before running anything.
3. Run it. If it trains models, put the MLflow run numbers in `experiment.md`.
4. Write `results.md`, whatever the result, and add a row to the table above.

Finished experiments stay as they are. To try something different, start a new number that links back.

## How this fits with MLflow

MLflow keeps what the computer records: every run's models, settings and scores. This folder keeps what people need: the question, the reasoning and the conclusion. One experiment can cover many runs.

## Rules

- Never use the final test set. It is opened only for a release ([ADR 0005](../docs/adr/0005-track-every-experiment-and-test-each-release-once.md)).
- This folder is public. Write group results only: no scans, patient identifiers or per-patient rows. Those stay in `data/`.

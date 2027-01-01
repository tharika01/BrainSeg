# Verify data and models

A model can be wrong without any error. These checks are chosen to expose that. Run them in order, because each relies on the one before.

The pipeline is built one step at a time. The pull request that builds a step adds its command in the last column.

## Data

| Check | Passes when | Command |
|---|---|---|
| Label counts | They match `docs/adr/0001-type-labels-need-tested-genes.md` exactly | `make verify-data` |
| No shared patients | No patient is in two folds, or in both the development and final test sets | `make verify-data` |
| Raw files untouched | Their checksums match the first record in `data/derived/` | `make verify-data` |
| Scan order | Swapping T1 and T1 contrast makes the check fail | `make verify-outlines` |
| Look at it | A person views about 12 prepared patients with outlines drawn on, including the worst overlaps | `make verify-outlines`, then open `data/derived/review/outlines.png` |

## Training

These catch broken training before hours are spent on it.

| Check | Passes when | What a failure means | Command |
|---|---|---|---|
| First loss | The first unvaried batch has a loss near 1.1, which is an even guess over three types | The last layer, labels or weights are wrong | `make verify-networks` |
| Memorize a few | It gets 12 patients, 4 of each type, all correct | The network cannot learn, or scans and labels are mismatched | `make verify-networks` |
| Shuffled labels | Trained on randomly mixed-up labels, balanced accuracy falls to about 33% | The answer is leaking in from somewhere | `make verify-radiomics` |
| Repeat it | The same settings and seed give nearly the same scores | Something random is not controlled, so small gains mean nothing | `make verify-radiomics` |

## Scores

| Check | Passes when | Command |
|---|---|---|
| Every patient once | Each development patient has exactly one held-back answer from each model | `make verify-runs` |
| Count it again | Separate code, reading only the saved answers, gets the same scores | `make verify-runs` |
| Better than guessing | The whole range for balanced accuracy is above 33% | `make verify-runs` |
| Better than the last | It is compared with the earlier model on the same patients, with a range for the difference | `make train-radiomics` and `make train-networks` print it |
| By type and hospital | Reported separately. One good average can hide a type that is never found | `make train-radiomics` and `make train-networks` print it |
| Hospital check | Trained on one hospital, tested on the other. A large drop is reported | `make hospital-check` |
| Look at mistakes | A person views the most confident wrong answers | `make review-mistakes`, then open `data/derived/review/mistakes.png` |

## Release

| Check | Passes when | Command |
|---|---|---|
| Save and reload | The reloaded models give identical answers on the same computer | `make check`, on made-up patients |
| Mac and RTX 5090 | Same type for every sample patient, confidence within 0.01 | Not built yet |
| Uncertain | Disagreement, low confidence and an empty outline each give the right result | Step 5 |
| Confidence is honest | On held-back answers, stated confidence matches how often they were right | Step 5 |
| Final test | Runs once, is recorded, and refuses a second try | Step 6 |
| Through the app | A sample patient gets the same answer from the app as from the models directly, with the release number stored | When the backend uses a release |

## Report

Results go in the experiment's `results.md`, with failures. Say how many patients each number rests on. A score with no range, or from patients the model trained on, is not a result.

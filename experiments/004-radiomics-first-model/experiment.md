# 004: How well do tumor measurements name the type?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | `4f3f00ca` logistic regression, `d7dd1b3a` boosted trees, `f515c63d` without flagged labels |

## Question

Can a simple model name the tumor type from measurements of its shape, brightness and texture? Do boosted trees do clearly better than logistic regression?

## Why

This is the first classifier, and the bar the networks have to beat. If boosted trees are not clearly better, we keep logistic regression, because it is easier to explain.

## What we expect

- Logistic regression around 65% to 75% balanced accuracy. Guessing scores 33%.
- Glioblastoma found most often. Astrocytoma and oligodendroglioma often confused with each other, because they look alike on MRI.
- Boosted trees not clearly better, since there are more measurements than rare patients to learn from.
- Little change without the flagged labels.

If mixed-up labels score well above 33%, an answer is leaking in and none of the other numbers count.

## What we do

- **Patients:** every development patient whose outline is large enough to measure. Never the final test set.
- **Method:** measure the whole tumor in MONAI's outline: 14 shape measurements, then 93 of brightness and texture on each of the four scans. Train through the five folds, choosing settings inside each round's training patients. Mistakes on a rare type cost more, in proportion to its rarity.
- **Compared with:** guessing, then boosted trees against logistic regression on the same patients.
- **Also:** logistic regression without the flagged labels, and training on randomly mixed-up labels.

## Run it

`make radiomics`, then `make train-radiomics`. The checks are `make verify-radiomics` and `make verify-runs`.

MLflow experiment: `004-radiomics-first-model`.

# 003: Does MONAI's outline hold for every patient?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | none |

## Question

[Experiment 001](../001-monai-outline-check/experiment.md) found the whole-tumor outline good on 72 patients. Is it as good for all 1,120, and who does it fail?

## Why

Every classifier depends on this outline. A type or hospital with poor outlines would give the classifiers a harder job there, and we should know before training.

## What we do

1. Prepared the four scans of every patient, combining UTSW's two skull-removal versions.
2. Ran MONAI's model and saved the whole-tumor outline.
3. Compared each outline with the hospital's, by type, hospital and whether a person had checked the hospital's outline.
4. Swapped T1 and T1 contrast for five patients, to prove a wrong scan order would be noticed.

The final test patients are included, because the app needs an outline for them too. Nothing is chosen from these numbers: the outline model was already fixed in ADR 0002.

## What we expect

- Median overlap near 0.9 for each type at each hospital, as in experiment 001.
- About 4% of patients under 0.5, since the sample had 3 in 72.
- A few empty outlines.
- Higher overlap where UTSW's outline came from software only, because both would then be software of a similar kind.

## Run it

```bash
make outlines
```

```bash
make verify-outlines
```

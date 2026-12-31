# 001: Can we trust MONAI's tumor outline?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | None. Nothing was trained |

## Question

How closely does MONAI's pretrained model match the hospitals' tumor outlines, for each tumor type and each hospital?

## Why

The classifiers will see whatever outline this model draws. It was trained on another dataset, BraTS 2018, so its published scores may not hold for our patients or for the rarer types.

## What we expect

No prediction was written before the first run. The model's published overlap is 0.90 for the whole tumor and 0.86 for the core.

## What we do

- **Patients:** 72, picked at random with a fixed seed: 12 of each type from each hospital. UTSW patients are only those with a hand-corrected outline.
- **Method:** MONAI `brats_mri_segmentation` 0.5.5, unchanged. We measure overlap (Dice, where 1 is identical) for the whole tumor and the core, and compare the core's size.
- **Compared with:** the hospitals' outlines. UTSW scans are tried with the FeTS brain alone and with both skull-removal versions combined.

The final test set had not been chosen yet, so some of these patients may end up in it. Nothing was trained or tuned on them.

## Run it

About two minutes on an M4 Max with both running at once. They need the datasets and the model in `data/`.

```bash
uv run --script experiments/001-monai-outline-check/run.py ucsf
```

```bash
uv run --script experiments/001-monai-outline-check/run.py utsw
```

# 001: Results

## Answer

The whole-tumor outline is good for every type at both hospitals. The core is not usable for astrocytoma or oligodendroglioma.

## Numbers

Overlap with the hospital's outline, 12 patients in each row. UTSW uses the combined scans.

| Hospital | Type | Whole tumor, median | Lowest | Core, median |
|---|---|---|---|---|
| UCSF | Glioblastoma | 0.91 | 0.63 | 0.95 |
| UCSF | Astrocytoma | 0.89 | 0.71 | 0.00 |
| UCSF | Oligodendroglioma | 0.90 | 0.35 | 0.00 |
| UTSW | Glioblastoma | 0.94 | 0.59 | 0.95 |
| UTSW | Astrocytoma | 0.92 | 0.39 | 0.00 |
| UTSW | Oligodendroglioma | 0.91 | 0.27 | 0.00 |

Combining UTSW's two versions raised the average whole-tumor overlap from 0.85 to 0.88 over its 36 patients. For glioblastoma alone it made no difference on average (0.92).

## What went wrong

- 3 of the 72 whole-tumor outlines scored under 0.5: one from UCSF and two from UTSW.
- The core disagrees because the two sides define it differently. MONAI's includes solid tumor that does not take up contrast, and the hospitals' does not. For the rarer types the model's typical core was 14 to 36 ml, while the hospitals' was 0.

## What it does not show

- 12 patients per row is few, so small differences between rows mean little.
- UCSF's outlines began as the output of models trained on BraTS and were then corrected, which may favor this model.
- It says nothing about naming the tumor type.

## What we do next

Classifiers use the whole-tumor outline only, and the app shows no inner regions until we train our own outline model. See [ADR 0002](../../docs/adr/0002-classifiers-use-monai-whole-tumor-outline.md).

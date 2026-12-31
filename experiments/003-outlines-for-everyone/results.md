# 003: Results

## Answer

Yes for most patients: the median overlap is about 0.9 for every labelled type at both hospitals. About 1 in 20 outlines is poor, and none is empty.

## Numbers

Overlap with the hospital's outline, where 1 is identical. "Lowest tenth" means a tenth of patients score below it.

| Hospital | Its outline | Type | Patients | Median | Lowest tenth | Under 0.5 |
|---|---|---|---|---|---|---|
| UCSF | Checked by hand | Glioblastoma | 368 | 0.92 | 0.76 | 9 |
| UCSF | Checked by hand | Astrocytoma | 84 | 0.94 | 0.79 | 3 |
| UCSF | Checked by hand | Oligodendroglioma | 13 | 0.90 | 0.51 | 2 |
| UCSF | Checked by hand | Unlabelled | 30 | 0.86 | 0.19 | 5 |
| UTSW | Checked by hand | Glioblastoma | 208 | 0.94 | 0.79 | 5 |
| UTSW | Checked by hand | Astrocytoma | 39 | 0.92 | 0.79 | 3 |
| UTSW | Checked by hand | Oligodendroglioma | 37 | 0.93 | 0.82 | 1 |
| UTSW | Checked by hand | Unlabelled | 78 | 0.87 | 0.58 | 4 |
| UTSW | Software only | Glioblastoma | 156 | 0.94 | 0.53 | 15 |
| UTSW | Software only | Astrocytoma | 38 | 0.95 | 0.81 | 0 |
| UTSW | Software only | Oligodendroglioma | 26 | 0.95 | 0.87 | 0 |
| UTSW | Software only | Unlabelled | 43 | 0.91 | 0.32 | 7 |

In all, 54 of 1,120 patients (4.8%) scored under 0.5, close to the 4% we expected.

Scan order: over five UCSF glioblastomas, active-tumor overlap averaged 0.86 in the right order and 0.04 with T1 and T1 contrast swapped. A wrong order would be noticed.

## What went wrong

- We expected software-only outlines to agree better with ours. Their median is no different, and more of them score under 0.5: 22 of 263 (8%), compared with 13 of 362 (4%) checked by hand at the same hospital. Nobody corrected those outlines, so a low score there may be the hospital's error, ours or both.
- **Most poor scores come from ours being much larger.** In 48 of the 54, our outline is more than twice the size of the hospital's. Nine patients have almost no overlap. The hospital marked under 2 ml in all nine and nothing at all in three, while ours covers 15 to 69 ml. Six of the nine have software-only hospital outlines.
- **It is not a flipped scan.** Mirroring the hospital's outline in any direction gave no overlap for those nine either.
- Unlabelled patients did worst, with 16 of 151 (11%) under 0.5. They do not train or test a classifier.

## What it does not show

- Which side is right when they disagree. On the review sheet, some of ours follow a clear bright area the hospital left unmarked, and others are scattered patches on both sides of the brain. Only an expert could judge them.
- UCSF's outlines began as the output of models trained on BraTS, which may favor this model.
- 13 UCSF oligodendrogliomas are too few to compare with the other groups.
- Whether poorer outlines make the type harder to name. That needs the classifiers.

## What we do next

Keep every outline, poor ones included, as agreed. Train the first classifier on them.

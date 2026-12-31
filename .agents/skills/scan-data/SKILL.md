---
name: scan-data
description: Label, split and file-format rules for BrainSeg's MRI datasets (UCSF-PDGM, UTSW-Glioma). Use when loading scans or masks, assigning tumor types, splitting patients, training a model, or computing metrics.
---

# Scan data

## Files

A case is four NIfTI volumes (`.nii` or `.nii.gz`): T1, T1 with contrast, T2, FLAIR. Both datasets are skull-stripped, co-registered and resampled to 1 mm, 240 × 240 × 155.

Apply the header's scale slope and intercept when reading intensities. Some copies store background as -32768, which only becomes 0 after scaling; skipping this gives a scan that loads without error and is wrong.

Mask values, the same in both datasets:

| Value | Region |
|---|---|
| 0 | Background |
| 1 | Dead core |
| 2 | Swelling |
| 4 | Active tumor |

There is no 3. Metrics and models that expect consecutive classes need an explicit remap.

## Tumor type

One rule for both hospitals, from genetics:

| IDH | 1p/19q | Type |
|---|---|---|
| Wildtype | not co-deleted | Glioblastoma, only if the diagnosis also says glioblastoma |
| Mutant | not co-deleted | Astrocytoma |
| Mutant | co-deleted | Oligodendroglioma |

Everything else has no type label: unknown IDH, IDH-mutant with unknown 1p/19q, wildtype that isn't glioblastoma, and wildtype with co-deletion. Those cases train the outline model only.

A build of the label table is right when it reproduces these counts:

| | UCSF | UTSW |
|---|---|---|
| Glioblastoma | 374 | 364 |
| Astrocytoma | 90 | 78 |
| Oligodendroglioma | 13 | 63 |
| No type label | 24 | 120 |
| **Scans** | **501** | **625** |

UCSF's 501 scans come from 495 patients; six are follow-ups.

## Splits

- Split by **patient**, so follow-up scans stay together.
- Stratify by type **and** hospital. The final test set is 20% of each type from each hospital.
- The final test set is opened once, after every choice is made. Choose models, thresholds and settings on validation data.
- Fit anything learned from data (normalization, feature scaling, feature selection) on training patients only.
- Check any pretrained model for overlap: 298 UCSF scans are also in BraTS 2021.

## Metrics

- Outline: Dice per region.
- Type: recall per type, balanced accuracy, and calibration. Overall accuracy hides failure here, because always answering glioblastoma scores about 75%.
- Report each hospital separately as well as together. 63 of 76 oligodendrogliomas come from UTSW, so a model can score well by recognising the hospital.
- Give a confidence interval with every score. The test set holds about 16 oligodendrogliomas, so one patient moves that recall by about 6 points.

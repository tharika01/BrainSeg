# 002: Results

## Answer

Neither version is good enough alone. Combining them keeps nearly all of the tumor.

## Numbers

Patients, out of 362, who lost more than a given share of their tumor:

| Version | Over 5% | Over 10% | Over 20% | Average lost | Most lost |
|---|---|---|---|---|---|
| FeTS only | 50 | 23 | 6 | 2.1% | 92% |
| ANTs only | 51 | 13 | 2 | 2.3% | 34% |
| **Combined** | **10** | **2** | **0** | **0.6%** | **14%** |

Wherever both tools kept a point, its value is identical, in all 625 patients. Combining them therefore changes no brightness.

## What went wrong

In the worst patient, FeTS removed much of the front of the brain, and 92% of the tumor with it.

## What it does not show

- 263 patients have no hand-corrected outline, so we cannot measure what they lost.
- Combining may bring back small pieces that are not brain. We did not measure how much.
- Some hand-corrected outlines may reach slightly past the brain themselves.

## What we do next

Use the combined version for every UTSW patient. [Experiment 001](../001-monai-outline-check/results.md) found that MONAI's outlines were slightly better on it.

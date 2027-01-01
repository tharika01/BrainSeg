# 005: Results

## Answer

No. Neither network beats logistic regression on measurements. DenseNet-121 comes level with it, at 67% balanced accuracy against 69%. It is clearly better than ResNet-18, so it is the network we keep.

## Numbers

Share of each type found, from held-back answers on 774 development patients. Brackets hold the likely range (95%). Guessing scores 33%.

| | Patients | Logistic regression (004) | DenseNet-121 | ResNet-18 |
|---|---|---|---|---|
| **Balanced accuracy** | 774 | **69% (64 to 74)** | **67% (62 to 72)** | **58% (53 to 63)** |
| Glioblastoma | 585 | 90% (87 to 92) | 92% (89 to 94) | 92% (89 to 94) |
| Astrocytoma | 129 | 68% (60 to 76) | 67% (59 to 75) | 57% (49 to 66) |
| Oligodendroglioma | 60 | 50% (38 to 62) | 42% (30 to 54) | 25% (16 to 37) |
| UCSF, balanced accuracy | 371 | 61% (55 to 69) | 67% (57 to 78) | 67% (56 to 78) |
| UTSW, balanced accuracy | 403 | 67% (60 to 73) | 66% (60 to 72) | 53% (48 to 59) |

Differences in balanced accuracy on the same patients:

| Comparison | Gain | Likely range |
|---|---|---|
| DenseNet-121 over ResNet-18 | 9 points | 5 to 13 |
| Logistic regression over DenseNet-121 | 2 points | -4 to 8 |
| Logistic regression over ResNet-18 | 11 points | 5 to 17 |

What DenseNet-121 named, by true type:

| True type | Named glioblastoma | Named astrocytoma | Named oligodendroglioma |
|---|---|---|---|
| Glioblastoma | 538 | 25 | 22 |
| Astrocytoma | 23 | 87 | 19 |
| Oligodendroglioma | 14 | 21 | 25 |

DenseNet-121 and logistic regression name the same type for 625 of the 774 patients:

| Both name | Patients | Correct |
|---|---|---|
| Glioblastoma | 513 | 97% |
| Astrocytoma | 86 | 79% |
| Oligodendroglioma | 26 | 62% |

**Checks**

| Check | Result |
|---|---|
| First loss | 1.10 for both, the loss of an even guess |
| Memorize 12 patients | 12 of 12 for both |
| Mac's graphics chip against its processor | No change in confidence, to five decimals |
| Scores recounted by separate code | Both runs match |

## What went wrong

- **We expected no clear winner between the networks.** DenseNet-121 won clearly. It has 11 million weights to ResNet-18's 33 million, which may help with so few patients, but we did not test why.
- **ResNet-18 fell just short of the 60% to 75% we expected.** It found only 15 of 60 oligodendrogliomas.
- **Both networks memorize.** Training loss ended near zero, as expected, while new patients were often named wrongly.

## What it does not show

- The best these networks can do. Each had one attempt with common starting settings, to keep the comparison fair.
- Whether leaving out the flagged labels would help the networks. Experiment 004 asked for this, and it is still to do.
- Whether an NVIDIA computer gives the same answers.
- How well they work at a hospital they never saw. See [experiment 006](../006-hospital-check/results.md).

## What we do next

- DenseNet-121 joins logistic regression in the final result, as [ADR 0003](../../docs/adr/0003-compare-radiomics-with-two-networks.md) decides.
- Agreement alone falls short of 90% correct for astrocytoma and oligodendroglioma, so the "Uncertain" rule needs its confidence cutoff ([ADR 0004](../../docs/adr/0004-say-uncertain-when-evidence-is-weak.md)).

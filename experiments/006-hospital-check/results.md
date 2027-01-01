# 006: Results

## Answer

Partly. No model falls to guessing, and glioblastoma is still found at least 73% of the time. Telling astrocytoma from oligodendroglioma does not carry over reliably. DenseNet-121, the network we keep, drops 13 points when it learns from UCSF alone.

## Numbers

Balanced accuracy on the 774 development patients. "Seen" is the same hospital's score in the five folds, where training included both hospitals. Brackets hold the likely range (95%).

| Model | Tested on | Seen | Never seen | Change |
|---|---|---|---|---|
| Logistic regression | UCSF | 61% | 69% (58 to 78) | +8 (-3 to 18) |
| ResNet-18 | UCSF | 67% | 64% (53 to 73) | -3 (-12 to 8) |
| DenseNet-121 | UCSF | 67% | 69% (61 to 75) | +2 (-9 to 13) |
| Logistic regression | UTSW | 67% | 62% (56 to 68) | -5 (-11 to 2) |
| ResNet-18 | UTSW | 53% | 55% (51 to 60) | +2 (-5 to 9) |
| **DenseNet-121** | **UTSW** | **66%** | **53% (49 to 58)** | **-13 (-20 to -6)** |

Share of each type found, seen then never seen:

| Model | Tested on | Glioblastoma | Astrocytoma | Oligodendroglioma |
|---|---|---|---|---|
| Logistic regression | UCSF | 92% to 96% | 81% to 40% | 10% to 70% |
| ResNet-18 | UCSF | 94% to 91% | 66% to 30% | 40% to 70% |
| DenseNet-121 | UCSF | 96% to 90% | 66% to 27% | 40% to 90% |
| Logistic regression | UTSW | 87% to 73% | 55% to 53% | 58% to 60% |
| ResNet-18 | UTSW | 90% to 94% | 48% to 66% | 22% to 6% |
| DenseNet-121 | UTSW | 88% to 94% | 69% to 58% | 42% to 8% |

Patients of each type:

| Hospital | Glioblastoma | Astrocytoma | Oligodendroglioma |
|---|---|---|---|
| UCSF | 294 | 67 | 10 |
| UTSW | 291 | 62 | 50 |

Separate code recounted all six runs to the same scores.

## What went wrong

- **Averages hide the damage.** DenseNet-121 looks steady at UCSF, yet it missed 49 of 67 astrocytomas and named 35 of them oligodendroglioma. Finding 9 of only 10 oligodendrogliomas hid that in the average.
- **The networks follow the mix they learned from.** Trained on UTSW, where oligodendroglioma is common, DenseNet-121 named it for 67 UCSF patients when 10 have it. Trained on UCSF, where it is rare, it named it for 8 UTSW patients when 50 have it. ResNet-18 did the same.
- **We expected every model to drop 5 to 15 points.** Only two of the six did. The rises at UCSF rest on 10 oligodendrogliomas, and every range there includes no change.
- **We expected radiomics to drop less than the networks.** At UTSW it dropped less than DenseNet-121, but ResNet-18 did not drop.

## What it does not show

- Why the results change. Different scanners, a different mix of types and fewer training patients all changed at once.
- How the final models will do at a third hospital. They learn from both of these, so this check is harsher than how they will be used.
- Anything firm about oligodendroglioma at UCSF, with 10 patients.

## What we do next

- Keep the choice of DenseNet-121. Balanced accuracy in the five folds picks the network, and this check was never meant to.
- Report this drop with every release. The app should not claim to work at other hospitals.
- Treat the "Uncertain" cutoffs as unproven at a new hospital, because they are fitted on hospitals the models have seen.

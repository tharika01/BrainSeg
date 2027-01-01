# 006: Do the models work at a hospital they never saw?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | Tested on UCSF: `2409a98e` logistic regression, `1a39ddf4` ResNet-18, `a0ec4d8c` DenseNet-121. Tested on UTSW: `6563d342`, `09cddcf1`, `477141ba`, in the same order |

## Question

How much worse does each model do when it trains on one hospital and is tested on the other?

## Why

Most oligodendrogliomas come from UTSW, so a model could learn to recognise the hospital instead of the tumor. A model like that would fail anywhere new.

## What we expect

- Every model does worse than in the five folds, by 5 to 15 points of balanced accuracy.
- The larger drop when training on UCSF alone, which has only 10 oligodendrogliomas to learn from.
- Radiomics drops less than the networks, because it has fewer ways to pick up a hospital's habits.

A score near 33% in the UTSW-to-UCSF direction would mean the model relies on the hospital.

## What we do

- **Patients:** the 774 development patients, split by hospital. Never the final test set.
- **Method:** train each model on one hospital with the same settings as before, and test it on every patient from the other. Then swap.
- **Compared with:** the same hospital's score in the five folds, from experiments 004 and 005. Those models trained on more patients, so part of any drop comes from having fewer.

## Run it

`make hospital-check`, about 6 hours on the M4 Max.

MLflow experiment: `006-hospital-check`.

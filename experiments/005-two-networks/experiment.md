# 005: Do image networks beat tumor measurements?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | `5a0ce744` ResNet-18, `09eabc59` DenseNet-121 |

## Question

Do ResNet-18 or DenseNet-121, looking at the scans themselves, name the type better than logistic regression on measurements? Which of the two is better?

## Why

The better network joins radiomics in the final result ([ADR 0003](../../docs/adr/0003-compare-radiomics-with-two-networks.md)). Logistic regression scored 69% balanced accuracy in [experiment 004](../004-radiomics-first-model/results.md), with a range from 64% to 74%.

## What we expect

- Both networks between 60% and 75% balanced accuracy, so close to radiomics. They learn from only 60 oligodendrogliomas.
- No clear winner between them: the range for the difference includes zero.
- Oligodendroglioma found least often, as with radiomics.
- Training loss close to zero by the end, because networks this size can memorize 620 patients.

A network whose range reaches down to 33% is no better than guessing, and we would look for a bug before trying other settings.

## What we do

- **Patients:** the 774 development patients, in the same five folds as experiment 004. Never the final test set.
- **Method:** each network trains from scratch on the 144 mm cube, for 50 epochs with 8 patients in a batch. Its answers come from the weights after the last epoch, so the held-back patients never decide when to stop.
- **Compared with:** logistic regression from experiment 004, on the same patients.
- **Changed:** only the kind of model. Both networks get identical settings and one attempt each.

## Run it

`make cubes`, then `make verify-networks`, then `make train-networks`. A speed test suggests about 9 hours for ResNet-18 and 14 for DenseNet-121 on the M4 Max.

MLflow experiment: `005-two-networks`.

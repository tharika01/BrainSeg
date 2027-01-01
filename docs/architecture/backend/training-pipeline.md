# Training pipeline

How BrainSeg's models are trained and tested. This is the agreed design, built one step at a time: the [build order](#build-order) says what exists.

## Labels

One row per patient records the type label, the reason, any flags and the hospital's original values. The hospital files are never changed. `make labels` writes the table to `data/derived/patients.csv`, and `make verify-data` checks it. The rule is in [ADR 0001](../../adr/0001-type-labels-need-tested-genes.md).

| Type | UCSF | UTSW | Total |
|---|---|---|---|
| Glioblastoma | 368 | 364 | 732 |
| Astrocytoma | 84 | 77 | 161 |
| Oligodendroglioma | 13 | 63 | 76 |
| **Labelled** | **465** | **504** | **969** |
| Unlabelled | 30 | 121 | 151 |

Flagged labels: UTSW glioblastomas under 55 whose IDH was checked only by tissue stain (43), and UCSF oligodendrogliomas marked "relative co-deletion" (4). One UTSW patient whose two hospital tables disagree on 1p/19q is unlabelled.

## Scans

UTSW supplies two skull-stripped versions of each scan. We keep a voxel if either version kept it, because each tool cut away more than 5% of the tumor in about 50 of the 362 hand-outlined patients. Combined, that falls to 10. See [experiment 002](../../../experiments/002-utsw-skull-removal/results.md).

## Split

The final test set is 20% of each type from each hospital, 195 patients in all, chosen by patient and opened once for each release. Once written, it cannot be changed by rebuilding the table. The other 774 patients, the development set, uses five-fold cross-validation: five rounds, each holding back a different fifth for checking. A single validation set would hold only about 12 oligodendrogliomas.

## Outlines

Classifiers use the whole-tumor outline from MONAI's pretrained model, in training and testing alike. `make outlines` draws one for every patient, and can be stopped and restarted. `make verify-outlines` compares them with the hospitals' own. See [ADR 0002](../../adr/0002-classifiers-use-monai-whole-tumor-outline.md).

Patients with a poor outline stay in, because the app will meet poor outlines too. An empty outline cannot train a classifier, and counts as a missed tumor in the final test.

## Models

Two kinds of model learn from the same patients and folds. See [ADR 0003](../../adr/0003-compare-radiomics-with-two-networks.md).

```mermaid
flowchart LR
    S[Four scans] --> O[MONAI outline]
    S --> R[Radiomics measurements]
    O --> R
    S --> C[144 mm cube]
    O --> C
    R --> L[Logistic regression]
    C --> N[DenseNet-121]
```

`make radiomics` measures every development patient, and `make train-radiomics` trains the first classifier. Logistic regression is the bar for the networks: 69% balanced accuracy in [experiment 004](../../../experiments/004-radiomics-first-model/results.md).

For the networks, `make cubes` cuts out the area around each tumor, `make verify-networks` checks in a few minutes that both can learn, and `make train-networks` trains them. Training takes many hours. After an interruption, run it again: finished folds are kept, and only the unfinished one starts over.

DenseNet-121 is the network we keep: 67% balanced accuracy, compared with 58% for ResNet-18. It comes level with logistic regression but does not beat it. See [experiment 005](../../../experiments/005-two-networks/results.md).

Full training runs on the M4 Max first. The same code runs on the RTX 5090.

## Choosing a model

The winner has the highest balanced accuracy: the share found correctly for each type, averaged over the three. Always answering glioblastoma scores 33%, compared with about 75% on plain accuracy.

## Hospital check

Most oligodendrogliomas come from UTSW, so a model could learn to recognise the hospital instead of the tumor. Within the development set, we train on each hospital alone and test on the other. A large drop is a warning. `make hospital-check` runs it for radiomics and both networks. Training on UCSF alone is the weaker check, because it has only about 10 oligodendrogliomas to learn from.

No model fell to guessing, but DenseNet-121 dropped 13 points at UTSW when it learned from UCSF alone, and astrocytoma and oligodendroglioma were often confused. Results at a new hospital need extra caution. See [experiment 006](../../../experiments/006-hospital-check/results.md).

## Uncertain

A type is named only when radiomics and the better network agree and both are confident enough. The cutoff comes from held-back answers. See [ADR 0004](../../adr/0004-say-uncertain-when-evidence-is-weak.md).

## Experiments, releases and the final test

Every experiment is saved in MLflow, good or bad. `make mlflow` opens the records in a browser. The final test reports the share found for each type, how often the result is "Uncertain", each hospital separately, and a likely range for every score. See [ADR 0005](../../adr/0005-track-every-experiment-and-test-each-release-once.md).

### Backups

The models and their records exist only on the computer that trained them, so copy them to another drive after each round of training:

```bash
make backup TO=/Volumes/MyDrive
```

This makes a new dated folder on the drive, holding MLflow's records and models, every model's answers, the label table and the hospitals' tables. Each copied file is compared with the original, and a folder ending in `.unfinished` is a backup that failed. Scans, outlines and measurements are left out, because they can be downloaded or computed again.

Use an encrypted drive, never a cloud folder: the copy holds patient tables. To restore, copy the folder's contents back into `data/` on the same path, because MLflow remembers where each model file was.

## Build order

Each step is its own pull request. It passes the checks in its decision record and in the [verification guide](../../../.agents/skills/verify-brainseg/models.md), and adds their commands to that guide.

1. **Labels and split (built):** the label table, the final test set and the five folds. The website's patient counts are corrected to match.
2. **Outlines (built):** combine the UTSW scans, prepare every scan and run MONAI's model on all 1,120 patients.
3. **Tracking and radiomics (built):** MLflow, the measurements and the first classifier.
4. **Networks (built, except the RTX 5090 check):** ResNet-18 and DenseNet-121 through all five folds, then the hospital check.
5. **Uncertain:** the confidence adjustment, the cutoff and the rule that gives one result.
6. **First release:** assemble it, open the final test and publish the result.

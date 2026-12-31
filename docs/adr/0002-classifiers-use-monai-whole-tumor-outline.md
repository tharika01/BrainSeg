# Classifiers use MONAI's whole-tumor outline

## Problem

A classifier needs to know where the tumor is. Hospital outlines exist for our patients, but nobody will supply one for a new scan in the app. A classifier trained on careful hospital outlines could do worse on the less perfect ones it meets in use, and our test scores would not show it.

## Decision

Use the whole-tumor outline from MONAI's pretrained model for every patient, in training, testing and the app. Do not use its inner regions.

Its core includes solid tumor that does not take up contrast, while both hospitals mark only dead and active tumor. [Experiment 001](../../experiments/001-monai-outline-check/results.md), on 12 patients of each type from each hospital, shows the effect. Scores are median overlap with the hospital's outline (Dice), where 1 is identical:

| | Glioblastoma | Astrocytoma and oligodendroglioma |
|---|---|---|
| Whole tumor | 0.91 to 0.94 | 0.89 to 0.92 |
| Core | 0.95 | About 0 |

**What we will build:** a step that prepares each patient's scans, runs MONAI's model and saves the whole-tumor outline with the model's version.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Train on the hospitals' outlines | The app will not have them, so scores would describe a situation that never happens. |
| Train our own outline model first | It would outline its own training patients unusually well, so classifiers would need outlines from copies that never saw each patient. Worth doing later, but it delays the first classifier. |
| Use MONAI's inner regions as well | They do not mean the same thing as the hospitals' regions, as the table shows. |
| Give classifiers the whole head with no outline | They would have to find the tumor and name it from few patients, and radiomics cannot work without an outline. |

## How we will verify it

- Unit tests that scans reach the model in the right order (T1 contrast, T1, T2, FLAIR). Swapping T1 and T1 contrast spoils the result without any error.
- An integration test that runs the step from scan files to a saved outline.
- Whole-tumor overlap with the hospital's outline for every patient, reported by type and hospital, against the sample above. Overlap below 0.5 is listed for a person to look at; the sample had 3 in 72.
- UTSW patients whose hospital outline was drawn by software are reported apart from the hand-corrected ones.

## Consequences

- The app cannot show dead core, active tumor or swelling until we train our own outline model.
- Replacing the outline model means outlining every patient again, then retraining and retesting the classifiers.
- MONAI's model was trained on BraTS 2018, not on our development set, so its outlines should not be better for those patients than for the final test set.

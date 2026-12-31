# 004: Results

## Answer

Yes, partly. Logistic regression reached 69% balanced accuracy, where guessing scores 33%. It finds most glioblastomas but only half of the oligodendrogliomas. Boosted trees are not clearly better, so we keep logistic regression.

## Numbers

Share of each type found, from held-back answers on 774 development patients. Brackets hold the likely range (95%).

| | Patients | Logistic regression | Boosted trees |
|---|---|---|---|
| **Balanced accuracy** | 774 | **69% (64 to 74)** | **70% (65 to 75)** |
| Glioblastoma | 585 | 90% (87 to 92) | 95% (93 to 97) |
| Astrocytoma | 129 | 68% (60 to 76) | 74% (65 to 80) |
| Oligodendroglioma | 60 | 50% (38 to 62) | 42% (30 to 54) |
| UCSF, balanced accuracy | | 61% (55 to 69) | 67% (59 to 76) |
| UTSW, balanced accuracy | | 67% (60 to 73) | 67% (61 to 73) |

On the same patients, trees gained 1 point, with a range from 4 points worse to 5 points better.

What logistic regression named, by true type:

| True type | Named glioblastoma | Named astrocytoma | Named oligodendroglioma |
|---|---|---|---|
| Glioblastoma | 524 | 38 | 23 |
| Astrocytoma | 20 | 88 | 21 |
| Oligodendroglioma | 5 | 25 | 30 |

**Checks**

| Check | Result |
|---|---|
| Mixed-up labels, five times | 34%, 36%, 31%, 36% and 32%, so no sign of a leak |
| The same training twice | Identical answers |
| Scores recounted by separate code | All three runs match |

## What went wrong

- **Oligodendroglioma is the weak spot.** Of 60, 25 were named astrocytoma. At UCSF only 1 of 10 was found.
- **Flagged labels may hurt.** Trained without them, the model gained about 3 points on the same 737 patients. The range runs from about 0 to 6, so this could still be luck.
- **Poor outlines go with more mistakes.** Of the 34 patients with an overlap under 0.5, 65% were named correctly, compared with 84% of the rest.

## What it does not show

- How well it works at a hospital it never trained on. That is the hospital check.
- Which measurements matter most.
- Whether 90% per type is reachable for "Uncertain". Oligodendroglioma looks hardest.

## What we do next

- Logistic regression is the bar for the two networks: 69%.
- Flagged labels stay in for now, as agreed in [ADR 0001](../../docs/adr/0001-type-labels-need-tested-genes.md). The gain is too uncertain to change the rule after seeing one result. Test it again with the networks.

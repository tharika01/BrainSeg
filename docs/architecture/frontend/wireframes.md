# Wireframes

Every screen in Cases, grouped by user flow. They show what goes where, not the final look: the website keeps its own colors, type and dark theme. **Only Create is agreed.** The rest are proposals, updated as we design each operation.

The brain is a drawing, and the results are made-up sample values. "Skip ahead" links stand in for waiting on the models and won't be in the app. Click a picture to see it larger.

## Flow map

Blue is the main path. Below each step are the other screens you can reach from it.

![Cases list, blank case, four scans ready, waiting in line, analyzing, result, with the other screens below each step](wireframes/flow-map.png)

## 1. Create a case

Agreed. The behaviour is in [ADR 0006](../../adr/0006-create-a-case.md).

| First visit | Cases list |
|---|---|
| ![First visit screen](wireframes/first-visit.png) | ![Cases list screen](wireframes/cases-list.png) |
| No cases yet, so the page invites you to start one. | One row per case. The status is always a word, never only a color. |

| Creating | Blank case |
|---|---|
| ![Creating screen](wireframes/creating.png) | ![Blank case screen](wireframes/blank-case.png) |
| The button is off while the case is made, so a double click does nothing. | Four empty slots. Start analysis stays off and says what is missing. On a phone the slots stack in one column. |

| Couldn’t create |   |
|---|---|
| ![Couldn’t create screen](wireframes/create-failed.png) |   |
| Nothing was saved. Try again is safe to press. |   |

## 2. Add scans

Proposal.

| Uploading | A scan needs attention |
|---|---|
| ![Uploading screen](wireframes/uploading.png) | ![A scan needs attention screen](wireframes/check-scan.png) |
| Each scan shows a preview once it is in. | A likely mix-up is a warning you can overrule. A file we can’t read is refused. |

| Ready to start |   |
|---|---|
| ![Ready to start screen](wireframes/ready-to-start.png) |   |
| All four are in, so Start analysis is on. |   |

## 3. Rename and delete

Proposal. Both work at any status.

| Rename | Delete |
|---|---|
| ![Rename screen](wireframes/rename.png) | ![Delete screen](wireframes/delete-case.png) |
| Asks people not to use a patient’s real name. | One confirmation, then the scans and results are erased. |

## 4. Analyze and see the result

Proposal.

| Waiting in the queue | Analyzing |
|---|---|
| ![Waiting in the queue screen](wireframes/waiting.png) | ![Analyzing screen](wireframes/analyzing.png) |
| Shows how many are ahead. You can leave the page. | The outline appears before the type is known. |

| Result | Uncertain |
|---|---|
| ![Result screen](wireframes/result.png) | ![Uncertain screen](wireframes/uncertain.png) |
| Type, confidence, size and a plain explanation. | A proper result, not an error. |

| No tumor region detected |   |
|---|---|
| ![No tumor region detected screen](wireframes/no-tumor.png) |   |
| Says a tumor can still be missed. |   |

## 5. When it stops

Proposal.

| Confirm cancelling | Cancelled |
|---|---|
| ![Confirm cancelling screen](wireframes/cancel-analysis.png) | ![Cancelled screen](wireframes/cancelled.png) |
| The scans stay in the case. | Keeps the steps that finished, and offers Rerun analysis. |

| Failed |   |
|---|---|
| ![Failed screen](wireframes/failed.png) |   |
| Names the step that broke and what to do next. |   |

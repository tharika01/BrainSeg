# Wireframes

Every screen in Cases, grouped by user flow. They show what goes where, not the final look: the website keeps its own colors, type and dark theme. **Only Create is agreed.** The rest are proposals, updated as we design each operation.

The brain is a drawing, and the results are made-up sample values. "Skip ahead" links stand in for waiting on the models and won't be in the app. Click a picture to see it larger.

## The whole board

Open the picture to zoom in.

[![Every screen on one board, grouped by user flow](wireframes/board.png)](wireframes/board.png)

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

## Add scans: pick a layout

Four ways to lay out the same page, at the same moment: T1 and T1 with contrast are in, T2 is uploading and FLAIR is missing. We keep one.

| A. Four across | B. A list |
|---|---|
| ![A. Four across screen](wireframes/layout-four.png) | ![B. A list screen](wireframes/layout-list.png) |
| Big previews side by side. This is the layout in the other pictures. | File name, progress and buttons line up, one scan per row. |

| C. Drop all four at once | D. One at a time |
|---|---|
| ![C. Drop all four at once screen](wireframes/layout-drop.png) | ![D. One at a time screen](wireframes/layout-guide.png) |
| Fastest to use. BrainSeg guesses each type and you check the guess. | Explains each scan as you add it. Slowest to use. |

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
| Type, confidence, size and a plain explanation, with a way back to every step. | A proper result, not an error. |

| No tumor region detected |   |
|---|---|
| ![No tumor region detected screen](wireframes/no-tumor.png) |   |
| Says a tumor can still be missed. |   |

## 5. Open a step after the run

Proposal. Every step stays open to look at once the run is over.

| Check scans | Find tumor |
|---|---|
| ![Check scans screen](wireframes/step-check.png) | ![Find tumor screen](wireframes/step-find.png) |
| What was checked, and each scan to compare. | The size of each region. Untick one to hide it. |

| Identify type | Identify type, when Uncertain |
|---|---|
| ![Identify type screen](wireframes/step-type.png) | ![Identify type, when Uncertain screen](wireframes/step-disagree.png) |
| How sure each model is, and the area it looked at. | Shows why no type was named. |

| A skipped step |   |
|---|---|
| ![A skipped step screen](wireframes/step-skipped.png) |   |
| Says why it was skipped. |   |

## 6. Open a step while it runs

Proposal. Any step can be opened at any time. Finished steps show their result, and the others say what the run is doing now.

| Check scans, already finished | Find tumor, already finished |
|---|---|
| ![Check scans, already finished screen](wireframes/run-check.png) | ![Find tumor, already finished screen](wireframes/run-find.png) |
| A line on top says which step is running. | The same line, above the outline. |

| A step that hasn’t started | A step, while still in the queue |
|---|---|
| ![A step that hasn’t started screen](wireframes/run-later.png) | ![A step, while still in the queue screen](wireframes/wait-step.png) |
| Names the running step. The result appears here when it is ready. | Shows how many cases are ahead. |

## 7. When it stops

Proposal.

| Confirm cancelling | Cancelled |
|---|---|
| ![Confirm cancelling screen](wireframes/cancel-analysis.png) | ![Cancelled screen](wireframes/cancelled.png) |
| The scans stay in the case. | Keeps the steps that finished, and offers Rerun analysis. |

| Failed | A later step, after a failure |
|---|---|
| ![Failed screen](wireframes/failed.png) | ![A later step, after a failure screen](wireframes/failed-step.png) |
| Names the step that broke and what to do next. | Says where the run stopped. |

| A later step, after cancelling |   |
|---|---|
| ![A later step, after cancelling screen](wireframes/cancelled-step.png) |   |
| Says when you cancelled. |   |

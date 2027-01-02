# Wireframes

Every screen in Cases, grouped by user flow. They show what goes where, not the final look: the website keeps its own colors, type and dark theme. **Sections 1 to 3 match their decision records.** The rest are proposals, updated as we design each operation.

The brain is a drawing, and the results are made-up sample values. "Skip ahead" links stand in for waiting on the models and won't be in the app. Click a picture to see it larger.

## The whole board

Open the picture to zoom in.

[![Every screen on one board, grouped by user flow](wireframes/board.png)](wireframes/board.png)

## Flow map

Blue is the main path. Below each step are the other screens you can reach from it.

![Cases list, blank case, four scans ready, waiting in line, analyzing, result, with the other screens below each step](wireframes/flow-map.png)

## 1. Create and find a case

Agreed. The behaviour is in [ADR 0006](../../adr/0006-manage-cases.md).

| First visit | Cases list |
|---|---|
| ![First visit screen](wireframes/first-visit.png) | ![Cases list screen](wireframes/cases-list.png) |
| No cases yet, so the page invites you to start one. | One row per case, with a pencil to rename it and a trash can to delete it. The status is always a word, never only a color. |

| Creating | Blank case |
|---|---|
| ![Creating screen](wireframes/creating.png) | ![Blank case screen](wireframes/blank-case.png) |
| The button is off while the case is made, so a double click does nothing. | Four empty slots, one row each. Start analysis stays off and says what is missing. |

| Couldn’t create | More than ten cases |
|---|---|
| ![Couldn’t create screen](wireframes/create-failed.png) | ![More than ten cases screen](wireframes/more-cases.png) |
| Nothing was saved. Try again is safe to press. | Newest first, 10 to a page. |

## 2. Add scans

Agreed. The behaviour is in [ADR 0007](../../adr/0007-manage-case-scans.md). Each row has a small preview, our file name or what went wrong, and its own buttons.

| Uploading | A file is refused |
|---|---|
| ![Uploading screen](wireframes/uploading.png) | ![A file is refused screen](wireframes/check-scan.png) |
| Each scan shows a preview once it is in. | The row says why. A bad replacement leaves the earlier scan in place. |

| The scans don’t line up | Ready to start |
|---|---|
| ![The scans don’t line up screen](wireframes/dont-line-up.png) | ![Ready to start screen](wireframes/ready-to-start.png) |
| The scans stay, but Start analysis is off. | All four are in, so Start analysis is on. |

| The sample patient |   |
|---|---|
| ![The sample patient screen](wireframes/sample-added.png) |   |
| Fills all four rows from a blank case. The real models run on it. |   |

**Later:** a warning for a likely mix-up, which you can overrule. It is added only if an experiment shows the check is reliable.

| A likely mix-up |   |
|---|---|
| ![A likely mix-up screen](wireframes/likely-mix-up.png) |   |
| Replace the scan, or keep it. |   |

## 3. Rename and delete

The behaviour is in [ADR 0006](../../adr/0006-manage-cases.md). Rename works at any status. Delete waits until a running analysis is cancelled. Both open from a row in the list or from the case's own page.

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

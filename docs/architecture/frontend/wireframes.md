# Wireframes

Every screen in Cases, grouped by user flow. They show what goes where, not the final look: the website keeps its own colors, type and dark theme. Each section names the decision record it follows.

The brain is a drawing, and the results are made-up sample values. Click a picture to see it larger.

## Flow map

```mermaid
flowchart LR
    L[Cases list] --> D[Draft: four scans]
    D -->|Start analysis| W[Waiting to start]
    W --> P[Progress, step by step]
    P --> R[Result]
    P -->|Cancel analysis| C[Cancelled]
    P -->|A step fails| F[Failed]
    C & F -->|Rerun analysis| W
    C & F -->|Change scans| D
    R -->|Rerun, when the models changed| W
    R -->|After a rerun| V[Previous analysis]
```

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

The next four sections follow [ADR 0008](../../adr/0008-analyze-a-case.md). On all of them:

- **The result or progress is on the left, and the scan on the right.** On a phone the scan comes below.
- **The outline covers the whole tumor**, in one light blue that shows up on black in both themes.
- **Cancel analysis sits at the top right** for as long as the case is being analyzed. Rename and Delete come back when it ends. Until then, a case can still be renamed from the list.
- **Made-up values are labelled.** A result from a real release has no such line.

## 4. Start and watch

| Starting | No models in use |
|---|---|
| ![Starting screen](wireframes/analysis/starting.png) | ![No models in use screen](wireframes/analysis/unavailable.png) |
| The button is off, so a second click does nothing. | Says why, and that the scans are saved. |

| Waiting to start | Check scans is running |
|---|---|
| ![Waiting to start screen](wireframes/analysis/waiting.png) | ![Check scans is running screen](wireframes/analysis/run-check.png) |
| You can leave the page. | The heading says what is happening now. |

| Find tumor is running | Identify type is running |
|---|---|
| ![Find tumor is running screen](wireframes/analysis/run-find.png) | ![Identify type is running screen](wireframes/analysis/run-type.png) |
| The scan is there to look at meanwhile. | The outline and its size appear before the type is known. |

| Explain is running | The service isn't responding |
|---|---|
| ![Explain is running screen](wireframes/analysis/run-explain.png) | ![The service isn't responding screen](wireframes/analysis/silent.png) |
| Usually too quick to notice. | The case stays as it is, and carries on by itself. |

| The connection drops |   |
|---|---|
| ![The connection drops screen](wireframes/analysis/offline.png) |   |
| The last progress stays on screen. |   |

## 5. The result

Each finished step opens in place, under the result. Several can be open at once.

| A type | No tumor region detected |
|---|---|
| ![A type screen](wireframes/analysis/result.png) | ![No tumor region detected screen](wireframes/analysis/none.png) |
| Type, confidence, size and a plain explanation. | Says a tumor can still be missed. |

| Uncertain, the models disagree | Uncertain, not sure enough |
|---|---|
| ![Uncertain, the models disagree screen](wireframes/analysis/disagree.png) | ![Uncertain, not sure enough screen](wireframes/analysis/unsure.png) |
| A proper result, not an error. | Both models name the same type, but too weakly. |

| Uncertain, too small | The sample patient |
|---|---|
| ![Uncertain, too small screen](wireframes/analysis/small.png) | ![The sample patient screen](wireframes/analysis/sample.png) |
| Smaller than any tumor the models learned from. | Says our models learned from this patient. |

| Check scans, opened | Find tumor, opened |
|---|---|
| ![Check scans, opened screen](wireframes/analysis/step-check.png) | ![Find tumor, opened screen](wireframes/analysis/step-find.png) |
| What was checked. | How the outline was made. |

| Identify type, opened | Identify type, when they disagree |
|---|---|
| ![Identify type, opened screen](wireframes/analysis/step-type.png) | ![Identify type, when they disagree screen](wireframes/analysis/disagree-step-type.png) |
| How sure Radiomics and DenseNet-121 each are. | Shows why no type was named. |

| Identify type, when not sure enough | Identify type, when too small |
|---|---|
| ![Identify type, when not sure enough screen](wireframes/analysis/unsure-step-type.png) | ![Identify type, when too small screen](wireframes/analysis/small-step-type.png) |
| The same, when both are too weak. | The limit, and the size of this one. |

| The outline won't load |   |
|---|---|
| ![The outline won't load screen](wireframes/analysis/no-outline.png) |   |
| Everything else stays, with Try again. |   |

## 6. When it stops

| Confirm cancelling | Cancelled |
|---|---|
| ![Confirm cancelling screen](wireframes/analysis/cancel.png) | ![Cancelled screen](wireframes/analysis/cancelled.png) |
| The scans stay in the case. | Steps that finished stay visible. |

| It finished first | Failed |
|---|---|
| ![It finished first screen](wireframes/analysis/toolate.png) | ![Failed screen](wireframes/analysis/failed.png) |
| The result, and a note that the cancel came too late. | Names the step, and what to do next. |

| After Change scans |   |
|---|---|
| ![After Change scans screen](wireframes/analysis/changed.png) |   |
| A draft again, with all four scans still there. |   |

## 7. Rerun and look back

| Different models are in use | A rerun that failed |
|---|---|
| ![Different models are in use screen](wireframes/analysis/newer.png) | ![A rerun that failed screen](wireframes/analysis/rerun-failed.png) |
| The only time a finished case offers Rerun. | The earlier result is one click away, at the bottom. |

| A previous analysis |   |
|---|---|
| ![A previous analysis screen](wireframes/analysis/previous.png) |   |
| Marked with its release. Show newest goes back. |   |

## 8. Dark and phone

Click a picture to zoom in.

**Every analysis screen in dark:**

[![Every analysis screen in the dark theme](wireframes/analysis/all-dark.png)](wireframes/analysis/all-dark.png)

**Every analysis screen at phone width:**

[![Every analysis screen at phone width](wireframes/analysis/all-phone.png)](wireframes/analysis/all-phone.png)

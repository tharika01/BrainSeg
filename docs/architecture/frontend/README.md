# Frontend: the user flow

The website has two tabs, Overview and Cases. Everything about a case happens inside Cases.

## From scans to a result

```mermaid
flowchart LR
    L[Cases list] -->|New case| D[Add four scans]
    D -->|Start analysis| P[Watch progress]
    P --> R[See the result]
```

If the analysis fails or is cancelled, the page says what happened and offers Rerun analysis. A case that never had a result also offers Change scans.

Clicking a case in the list opens it wherever it had got to.

People can leave at any point. The case is stored on the server, so it is in the same place when they return, even if their session ended. Only an upload still in progress is lost.

## Pages and addresses

| Address | Page |
|---|---|
| `#cases` | The list of cases, 10 to a page, with the New case button. Later pages add `?page=2` |
| `#cases/<case ID>` | One case. What it shows depends on the case's status |
| `#cases/<case ID>/analyses/<analysis ID>` | The same case, showing a previous analysis |

One case page serves every status, so a link or a refresh always shows where the case is now. On a previous analysis, the name, status and buttons stay about the newest.

## What each status shows

| Status | On the page | Buttons |
|---|---|---|
| Draft | Four scan slots with previews | Start analysis, Rename, Delete. On a blank case, Use the sample patient |
| Analyzing | The four steps. The outline appears as soon as it is ready | Cancel. Rename and Delete come back when it ends |
| Done | The result. Every finished step can be opened | Rename, Delete, and Rerun analysis when a different release is in use |
| Failed | Which step failed, in plain words | Rerun analysis, Rename, Delete, and Change scans if the case never had a result |
| Cancelled | That you cancelled it, and any steps that finished | The same as Failed |

"Uncertain" and "No tumor region detected" are results, so those cases are Done, not Failed.

Built so far for Analyzing: the steps with what each one found, what is happening now, and the scan in 3D with its outline. Cancel analysis works too, and the page says when the analysis service isn't responding. Every result, a failure and a cancelled analysis have their page, with Rerun analysis, Change scans and a link to the previous result, and the steps of a finished case open in place.

The 3D view is in `frontend/src/viewer/`. `headView.ts` is the only file that uses NiiVue, and it loads only when a case shows its scan. One picture is large, and pressing a small one swaps them.

## Screens

[Wireframes](wireframes.md) show every screen and how they connect.

## Rules for every page

- **The server decides what is allowed.** Hiding a button is a courtesy. The API checks the same rule, because the case may be open in another tab.
- **Progress comes from asking.** While a case is Analyzing, the page asks the API for its status twice a second, and every second while the case waits in the queue. Each step stays on screen for a moment, even when it ended sooner.
- **Previews come first.** Four small pictures load at once, and the full 3D scans load behind them.
- **Every error says what to do next**, in plain English.

# Frontend: the user flow

The website has two tabs, Overview and Cases. Everything about a case happens inside Cases.

## From scans to a result

```mermaid
flowchart LR
    L[Cases list] -->|New case| D[Add four scans]
    D -->|Start analysis| P[Watch progress]
    P --> R[See the result]
```

If the analysis fails or is cancelled, the page says what happened and offers two ways on: Rerun analysis, or Change scans.

Clicking a case in the list opens it wherever it had got to.

People can leave at any point. The case is stored on the server, so it is in the same place when they return, even if their session ended. Only an upload still in progress is lost.

## Pages and addresses

| Address | Page |
|---|---|
| `#cases` | The list of cases, 10 to a page, with the New case button. Later pages add `?page=2` |
| `#cases/<case ID>` | One case. What it shows depends on the case's status |

One case page serves every status, so a link or a refresh always shows where the case is now.

## What each status shows

| Status | On the page | Buttons |
|---|---|---|
| Draft | Four scan slots with previews | Start analysis, Rename, Delete. On a blank case, Use the sample patient |
| Analyzing | The four steps. The outline appears as soon as it is ready | Cancel, Rename. Delete needs a cancel first |
| Done | The result. Every finished step can be opened | Rename, Delete, and Rerun analysis when a newer release is in use |
| Failed | Which step failed, in plain words | Rerun analysis, Change scans, Rename, Delete |
| Cancelled | That you cancelled it, and any steps that finished | Rerun analysis, Change scans, Rename, Delete |

"Uncertain" and "No tumor region detected" are results, so those cases are Done, not Failed.

## Screens

[Wireframes](wireframes.md) show every screen and how they connect.

![Map of the Cases screens](wireframes/flow-map.png)

## Rules for every page

- **The server decides what is allowed.** Hiding a button is a courtesy. The API checks the same rule, because the case may be open in another tab.
- **Progress comes from asking.** While a case is Analyzing, the page asks the API for its status every couple of seconds, and less often while the case waits in the queue.
- **Previews come first.** Four small pictures load at once, and the full 3D scans load behind them.
- **Every error says what to do next**, in plain English.

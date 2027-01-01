# Frontend: the user flow

The website has two tabs, Overview and Cases. Everything about a case happens inside Cases.

## From scans to a result

```mermaid
flowchart TD
    L[Cases list] -->|New case| D["Case page, Draft:<br/>add, replace or remove<br/>the four scans"]
    L -->|Click a case| S{Its status?}
    S -->|Draft| D
    S -->|Analyzing| R["Progress:<br/>four steps, updated live"]
    S -->|Done| E["Result:<br/>outline, type and explanation"]
    S -->|Failed or Cancelled| X["What happened, and<br/>Rerun analysis"]
    D -->|Start analysis| R
    R -->|Finished| E
    R -->|Something broke, or Cancel| X
    X -->|Rerun analysis| R
    X -->|Change scans| D
```

People can leave at any point. The case is stored on the server, so it is in the same place when they return, even if their session ended. Only an upload still in progress is lost.

## Pages and addresses

| Address | Page |
|---|---|
| `#cases` | The list of cases, with the New case button |
| `#cases/<case ID>` | One case. What it shows depends on the case's status |

One case page serves every status, so a link or a refresh always shows where the case is now.

## What each status shows

| Status | On the page | Buttons |
|---|---|---|
| Draft | Four scan slots with previews | Start analysis, Rename, Delete |
| Analyzing | The four steps. The outline appears as soon as it is ready | Cancel, Rename, Delete |
| Done | The result. Every finished step can be opened | Rename, Delete, and Rerun analysis when a newer release is in use |
| Failed | Which step failed, in plain words | Rerun analysis, Change scans, Rename, Delete |
| Cancelled | That you cancelled it, and any steps that finished | Rerun analysis, Change scans, Rename, Delete |

"Uncertain" and "No tumor region detected" are results, so those cases are Done, not Failed.

## Rules for every page

- **The server decides what is allowed.** Hiding a button is a courtesy. The API checks the same rule, because the case may be open in another tab.
- **Progress comes from asking.** While a case is Analyzing, the page asks the API for its status every couple of seconds, and less often while the case waits in the queue.
- **Previews come first.** Four small pictures load at once, and the full 3D scans load behind them.
- **Every error says what to do next**, in plain English.

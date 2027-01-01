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

## Screen sketches

These show what goes where, not the final look, which follows the website's own colors and type. Names and results are examples. The other screens are sketched as we design their operations.

### The Cases list

![The Cases list, with a New case button above one row per case](sketches/cases-list.svg)

1. **New case** opens a blank case straight away. While it works, the button is off and reads "Creating…". If it fails, the message and a Try again button appear just below this heading.
2. **Each row** is one case. Clicking it opens the case. The picture is a preview of a scan, and is plain grey until there is one.
3. **The status** is always a word, never only a color.

With no cases yet, the rows are replaced by "No cases yet" and a line inviting you to start one.

### A blank case

![A blank case, with four empty scan slots](sketches/blank-case.svg)

1. **The name** starts as a short code. Rename works at any time, and asks people not to use a patient's real name.
2. **The status** stays at the top of the page through every stage.
3. **Four slots**, one for each scan. On a phone they stack in one column.
4. **Start analysis** stays off until all four scans are in, and the line beside it says what is missing.

## Rules for every page

- **The server decides what is allowed.** Hiding a button is a courtesy. The API checks the same rule, because the case may be open in another tab.
- **Progress comes from asking.** While a case is Analyzing, the page asks the API for its status every couple of seconds, and less often while the case waits in the queue.
- **Previews come first.** Four small pictures load at once, and the full 3D scans load behind them.
- **Every error says what to do next**, in plain English.

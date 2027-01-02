# Analyze a case: start, watch, cancel, rerun and change scans

> **Partly built.** Start works, the page watches, and the scan shows in 3D with its outline. The outline worker finds the tumor, the type worker ends the case with a type or "Uncertain" and its reason, and Cancel stops an analysis. An analysis can be rerun, and a previous one opened. Change scans makes a failed or cancelled case a draft again. The page also says when no worker is there. So far the outline can come from the real model, and the tumor type is always made up. The requests in this design:

| Operation | Request |
|---|---|
| Start | `POST /api/cases/{case_id}/analyze` |
| Watch progress | `GET /api/cases/{case_id}` |
| Cancel | `POST /api/cases/{case_id}/cancel` |
| Rerun | The same request as Start |
| View a previous analysis | `GET /api/cases/{case_id}/analyses/{analysis_id}` |
| Change scans | `POST /api/cases/{case_id}/change-scans` |
| See a scan in 3D | `GET /api/cases/{case_id}/scans/{scan_type}` |
| See the outline | `GET /api/cases/{case_id}/analyses/{analysis_id}/outline` |

A **case** and its **scans** are covered by [ADR 0006](0006-manage-cases.md) and [ADR 0007](0007-manage-case-scans.md).

## Problem

Running the models takes far longer than a web request should. People will double-click, lose their connection, close the tab, or change a scan in another tab while the case is starting. None of that may run a case twice, leave it half started, or produce a result from scans nobody chose.

## Decision

### Start

- **Start returns before any model runs.** It saves the work to do, and the workers pick it up.
- **The request has no body.** The server uses the scans saved in the case, so the browser can't send the wrong ones.
- **The server checks everything again.** The button is off until the scans are ready, but another tab may have changed them since.
- **Everything is saved in one database step.** A crash leaves either a complete start or an untouched draft.
- **Starting twice gives one analysis.** The second request gets the same case back.
- **The release is fixed at Start.** A release is the numbered set of models we use. If a newer one comes into use while a case waits, that case keeps the one it started with. Both workers then always use the same set.
- **Postgres holds the "in use" mark, and is the only place that does.** MLflow keeps the releases and their final tests, and a release can't be put in use without its final test. Start can then read the mark and save the analysis in one database step.
- **There is no limit on waiting cases.** They run in the order they were started.
- **The trial models have number -1.** They are the real outline model with made-up type models, so the app can show a real outline before the first release. `make trial-release` puts them in use, where `BRAINSEG_STAND_IN=1` is set. The page says "The outline is from a real model. The tumor type is made up." They are not a release: no final test was run.
- **Made-up models have number 0.** They let us build and test the app without real ones, which count from 1. `make stand-in-release` puts them in use. They work only where `BRAINSEG_STAND_IN=1` is set, and everywhere else it is as if no release were in use. Their analyses say "Made-up values." beside the release number. Which result they give depends only on which scans are brightest, so swapping files shows every kind of result. The [verify guide](../../.agents/skills/verify-brainseg/features/analysis.md) has the table.

### What we will build

| Request | What it does | Request body | Success |
|---|---|---|---|
| `POST /api/cases/{case_id}/analyze` | Starts an analysis, or returns the case if one is running | None | `202` started or `200` already running, a case |

`202` means the work was accepted but isn't finished.

What Start saves, all together:

| Record | What it holds |
|---|---|
| Analysis | Its ID, the case, the four scans' IDs and fingerprints, the release, its status, and when it started |
| Four steps | `check_scans`, `find_tumor`, `identify_type` and `explain`, all `waiting` |
| Job | One job in the outline queue, pointing at the analysis |
| Case | Its status, now `analyzing` |

### Errors

Errors use the [shape and the common codes every API shares](../architecture/backend/README.md#errors).

| Request | Status | Code | Message |
|---|---|---|---|
| Start | `409` | `scans_missing` | "Add all four scans before you start." |
| Start | `409` | `scans_do_not_match` | "These scans don't belong together. Check the notes beside them, then start again." |
| Start | `503` | `analysis_not_available` | "Analysis isn't available yet, because no models are in use. Your scans are saved." |
| Start | `409` | `already_analyzed` | "This case already has a result from the models in use." |
| Start | `503` | `storage_unavailable` | "We couldn't start the analysis. Please try again." |

They are checked in this order: a running analysis is returned, then no models in use, then a result from the same models, then the scans. With no models in use, adding scans wouldn't help, so that is said first.

After a `409`, the website asks for the case again, so the page shows the scans as they are now.

### User flow

**Start an analysis**

```mermaid
flowchart TD
    D[Draft with four good scans] --> C[Click Start analysis]
    C --> S{Server checks again}
    S -->|All good| P[Progress page, steps waiting]
    S -->|Scans changed in another tab| F[Page shows what to fix]
    S -->|Can't start right now| M[Message with Try again]
    P --> L[Stay, or leave and come back]
```

Until the scans are ready, Start is off and says why. If it can't start, the case stays a draft.

### Sequence diagrams

**1. Start**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    U->>W: Start analysis
    W->>W: Turn the button off, show "Starting…"
    W->>A: POST /api/cases/{id}/analyze
    rect rgba(128, 128, 128, 0.15)
        Note over A,P: One database step
        A->>P: Lock the case and read it
        P-->>A: Draft, with its four scans
        A->>P: Which release is in use?
        P-->>A: The release
        A->>A: Check the scans belong together
        A->>P: Save the analysis and four waiting steps
        A->>P: Add a job to the outline queue
        A->>P: Set the case to analyzing
        A->>P: Save it all and unlock
    end
    A-->>W: 202 and the case
    W-->>U: Progress page, steps waiting
    P-)O: There is a new job
    O->>P: Claim the job
```

The worker hears about the job only once everything is saved, so it can never find half a start. It may claim the job before or after the reply reaches the website.

**2. Double click, or two tabs at once**

```mermaid
sequenceDiagram
    participant W1 as First click
    participant W2 as Second click
    participant A as API
    participant P as Postgres
    W1->>A: POST analyze
    W2->>A: POST analyze
    A->>P: First: lock the case
    A->>P: Second: lock the case
    Note over A,P: The second waits for the first
    A->>P: First: save everything and unlock
    A-->>W1: 202 and the case
    P-->>A: Second: the case is analyzing
    A-->>W2: 200 and the same case
    Note over W1,W2: One analysis, one job
```

**3. It starts, but the reply is lost**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: Start analysis
    W->>A: POST analyze
    A->>P: Save everything
    A--xW: The connection drops
    W-->>U: Message with Try again
    U->>W: Try again
    W->>A: POST analyze
    A->>P: Lock the case and read it
    P-->>A: Already analyzing
    A-->>W: 200 and the case
    W-->>U: Progress page
```

If the first analysis has already ended by then, the rules for Rerun decide what happens.

**4. Another tab removes a scan first**

```mermaid
sequenceDiagram
    participant T as Other tab
    participant W as This tab
    participant A as API
    participant P as Postgres
    T->>A: Remove the T2 scan
    A->>P: Lock the case, empty the slot, unlock
    A-->>T: 204
    W->>A: POST analyze
    A->>P: Lock the case and read it
    P-->>A: Draft, with three scans
    A-->>W: 409 scans_missing
    W->>A: GET the case
    A-->>W: The case, with T2 missing
    Note over W: T2 is empty, and Start is off
```

**5. Another tab changes a scan just after Start**

```mermaid
sequenceDiagram
    participant W as This tab
    participant T as Other tab
    participant A as API
    participant P as Postgres
    W->>A: POST analyze
    A->>P: Save everything
    A-->>W: 202 and the case
    T->>A: Replace the T2 scan
    A->>P: Lock the case and read it
    P-->>A: Analyzing
    A-->>T: 409 not_a_draft
    Note over T: The scans being analyzed stay as they are
```

**6. No release is in use**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: Start analysis
    W->>A: POST analyze
    A->>P: Lock the case, look for the release in use
    P-->>A: There is none
    A->>P: Unlock, with nothing saved
    A-->>W: 503 analysis_not_available
    W-->>U: The message. The case is still a draft
```

**7. The API crashes partway**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: Start analysis
    W->>A: POST analyze
    A->>P: Lock the case, save the analysis
    Note over A: The API crashes
    P->>P: Undo it all and unlock the case
    W-->>U: Message with Try again
    Note over U,P: Still a draft, so Try again starts it properly
```

**8. No worker is running**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    W->>A: POST analyze
    A->>P: Save everything
    A-->>W: 202 and the case
    Note over P: The job waits, and nothing is lost
    O->>P: The worker starts and looks for jobs
    P-->>O: The oldest waiting job
```

## Watch progress

- **The page asks for the case it is showing**, with the request that already opens a case. It reads one case, not the list.
- **It asks twice a second while a step runs, and every second while the case waits.** It stops when the case is done, failed or cancelled. One case is read by its ID, so this is cheap.
- **Every step is shown in order, each for at least 0.7 seconds.** Some steps take less time than that, and several can end between two answers. The page shows them one after another, so a fast analysis can end up to about 3 seconds after the server finished. It shows only what was known at that step, and never a step that was skipped. A failure, a cancel or a service that isn't responding shows at once, and so does a case that was already further along when the page opened.
- **One question at a time.** The next one goes out only after the last is answered, so a slow server isn't flooded and replies can't arrive out of order.
- **After a lost connection it asks every 5 seconds**, and keeps the last progress on screen.
- **A hidden tab stops asking**, and asks at once when someone returns to it. An analysis that has ended is asked about on return too, because it may have been rerun in another tab.
- **Each step is saved as soon as it ends**, so the outline appears before the type is known.
- **The work never depends on the page.** Closing it changes nothing.

### What the reply adds

A case gains one field, `analysis`. It is null for a draft. Otherwise it holds the newest analysis:

```json
{
  "id": "c41d7a90-2f6e-4b8e-8a53-6d0f9b1e7c22",
  "release": 1,
  "made_up": null,
  "started_at": "2027-01-02T09:30:00Z",
  "finished_at": "2027-01-02T09:32:00Z",
  "steps": [
    { "step": "check_scans", "status": "done" },
    { "step": "find_tumor", "status": "done" },
    { "step": "identify_type", "status": "done" },
    { "step": "explain", "status": "done" }
  ],
  "service_responding": true,
  "outline_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/analyses/c41d7a90-2f6e-4b8e-8a53-6d0f9b1e7c22/outline",
  "volume_ml": 42.0,
  "model_answers": [
    { "model": "radiomics", "glioblastoma": 0.86, "astrocytoma": 0.09, "oligodendroglioma": 0.05 },
    { "model": "densenet", "glioblastoma": 0.82, "astrocytoma": 0.12, "oligodendroglioma": 0.06 }
  ],
  "result": "glioblastoma",
  "confidence": 0.82,
  "uncertain_because": null,
  "size_limit_ml": 8.3,
  "explanation": "We found an area that looks like a tumor. Its pattern on the four scans is most like a glioblastoma."
}
```

The numbers are made up. `made_up` is `everything` for release 0, `type` for the trial models and null for a real release. A field with nothing to show yet is null. `confidence` is the lower of the two models' confidence in the type they agree on. `densenet` is DenseNet-121 and `radiomics` is Radiomics, and the page shows those names. ResNet-18 isn't part of a release, so it stays on the Overview page.

`uncertain_because` is why an "Uncertain" result has no type: `models_disagree`, `not_sure_enough` or `too_small`. `size_limit_ml` is the release's size limit, so the page can say what "too small" means. Both are saved with the result, because the other saved values can't settle the reason: two agreeing answers look the same whether the tumor was too small or the cutoff too high. They would also change meaning if the rule ever did. Size is checked first, then whether the models agree, then whether they are sure enough. If several apply, the first one is given.

What is filled in at each point:

| The case is | Steps | Also filled in |
|---|---|---|
| Waiting in the queue | All `waiting` | |
| Finding the tumor | `done`, `running`, `waiting`, `waiting` | |
| Identifying the type | `done`, `done`, `running`, `waiting` | `outline_url` and `volume_ml` |
| Done, with a type | All `done` | Everything except `uncertain_because` |
| Done, Uncertain | All `done` | Everything except `confidence` |
| Done, no tumor region detected | `done`, `done`, `skipped`, `done` | `result` and `explanation` |
| Failed at Find tumor | `done`, `failed`, `skipped`, `skipped` | |

- **`skipped` means a step never ran**, after a failure as well as when there is no tumor region. In a failed case the page words it "Not run".
- **`service_responding` is false when the worker this case needs now has been silent for a minute.** An analysis that has ended needs no worker, so it is true.
- **The page doesn't say how many cases are ahead.** It says "Waiting to start. Your analysis is in line and will start by itself, so you can leave this page."
- **A finished case opens its steps in place**, several at once. Each says what the step did. Identify type shows how sure each model is, except when the tumor is too small, because those answers can't be trusted.
- **A confidence is never shown as 100% or 0%.** It says "over 99%" or "under 1%", because no model is certain.
- **A failed case doesn't send technical details.** The page names the step and offers Rerun analysis and Change scans. The details go in the server's log, with no patient data.
- **A failure at Check scans has its own words.** The saved files themselves may be damaged, so the page doesn't say they are safe. It says to choose Change scans and add all four again, or to create a new case when the scans can't change. Identify type reads the scans again, so its failure doesn't say they are safe either.
- **An outline under 1 ml is shown as "less than 1 ml".** Rounding it to "0 ml" would say there was nothing.

### User flow: watch progress

**Watch an analysis**

```mermaid
flowchart TD
    W[Waiting to start] --> C[Check scans]
    C --> F[Find tumor]
    F -->|Found| O[Outline size appears]
    O --> T[Identify type]
    T --> R[Explain, then the result]
    F -->|None found| N[No tumor region detected]
```

If a step fails, the page names it and offers Rerun analysis and Change scans. People can leave at any point and come back to where the case is now.

### Sequence diagrams: watch progress

**W1. A normal run**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    participant T as Type worker
    W->>A: GET the case
    A->>P: Read the case, its scans and newest analysis
    A-->>W: Waiting to start
    O->>P: Claim the job, check_scans is running
    O->>O: Check the four scan files
    O->>P: check_scans is done, find_tumor is running
    W->>A: GET the case, a second later
    A-->>W: Finding the tumor
    O->>O: Run the outline model
    O->>P: Save the outline, find_tumor is done, add the type job
    W->>A: GET the case, half a second later
    A-->>W: Outline found, 42 ml
    P-)T: There is a new job
    T->>P: Claim the job, identify_type is running
    T->>T: Run both type models
    T->>P: Save both answers, explain is running
    T->>T: Write the explanation
    T->>P: Save the result, the case is done
    W->>A: GET the case
    A-->>W: Done, with the result
    Note over W: Stops asking
```

**W2. No tumor region is detected**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    O->>O: Run the outline model
    Note over O: The outline is empty
    O->>P: identify_type is skipped, save the result, the case is done
    W->>A: GET the case
    A-->>W: Done, no_tumor_detected
    Note over W: Says a tumor can still be missed
```

**W3. A step fails**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    O->>O: Run the outline model
    Note over O: It fails on every try
    O->>P: find_tumor failed, later steps skipped, the case failed
    W->>A: GET the case
    A-->>W: Failed, with the four steps
    Note over W: Find tumor didn't finish. Rerun or Change scans
```

**W4. Leave, then come back**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant K as Workers
    U->>W: Close the tab
    Note over W: Stops asking
    K->>P: Keep working, and save each step
    U->>W: Open the case again
    W->>A: GET the case
    A->>P: Read it
    A-->>W: Where it is now
    W-->>U: Progress, or the result
```

**W5. The connection drops while watching**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    W->>A: GET the case
    A--xW: No reply
    W-->>U: Keep the last progress, say we're reconnecting
    W->>A: GET the case, 5 seconds later
    A-->>W: Where it is now
    W-->>U: The message goes, progress updates
```

**W6. Another tab cancels and deletes the case**

```mermaid
sequenceDiagram
    participant T as Other tab
    participant W as This tab
    participant A as API
    T->>A: Cancel, then delete
    A-->>T: Deleted
    W->>A: GET the case
    A-->>W: 404 case_not_found
    Note over W: Says the case may have been deleted, and stops asking
```

## Cancel

| Request | What it does | Request body | Success |
|---|---|---|---|
| `POST /api/cases/{case_id}/cancel` | Stops the analysis | None | `200`, a case |

- **Cancel is the only button at the top while a case is being analyzed.** Delete couldn't be used then, and the case can still be renamed from the list.
- **The page asks first**, because the work so far is lost.
- **The status changes at once.** Steps that finished stay `done`, and the rest become `cancelled`. A waiting job is removed.
- **A model that is already running isn't interrupted.** It finishes its step, and Postgres refuses the late result.
- **Cancel means "make sure it isn't running".** If the analysis has already ended, the reply is the case as it is, not an error. The page then says "The analysis finished before it could be cancelled."
- **A draft has nothing to cancel**, so it gets `409 not_analyzing`: "There is no analysis to cancel."
- **If nothing could be saved**, the reply is `503 storage_unavailable`: "We couldn't cancel the analysis. Please try again." The question stays open, and trying again is safe.
- **The question closes by itself when the analysis ends.** If it finished, the page shows the same note as above. If it failed or was cancelled in another tab, the page's own heading says so.
- **The Cancelled page says what is left.** With a finished outline, it says you can still see it and that there is no tumor type. Without one, it says there is no result and that the scans are saved.

### User flow: cancel

**Cancel an analysis**

```mermaid
flowchart TD
    A[Click Cancel analysis] --> B{Are you sure?}
    B -->|Keep going| C[Nothing changes]
    B -->|Cancel it| D{Still running?}
    D -->|Yes| E[Cancelled, with Rerun and Change scans]
    D -->|It just finished| F[The result, and a note that it finished first]
```

### Sequence diagrams: cancel

**C1. Cancel while a model is running**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    O->>O: Run the outline model
    U->>W: Cancel analysis, then confirm
    W->>A: POST cancel
    A->>P: Lock the case. Is it analyzing?
    P-->>A: Yes
    A->>P: Case and unfinished steps are cancelled
    A-->>W: 200 and the case
    W-->>U: Cancelled
    O->>P: Save the outline
    P-->>O: Refused, it was cancelled
    O->>O: Delete the outline, take the next job
```

**C2. It finishes just before the cancel**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant T as Type worker
    U->>W: Cancel analysis, then confirm
    T->>P: Save the result, the case is done
    W->>A: POST cancel
    A->>P: Lock the case. Is it analyzing?
    P-->>A: No, it is done
    A-->>W: 200 and the finished case
    W-->>U: The result, and a note that it finished first
```

## Rerun

Rerun uses the same request as Start, `POST /api/cases/{case_id}/analyze`, and the same four scans. What it does depends on the case:

| The case is | What happens |
|---|---|
| `failed` or `cancelled` | `202`, a new analysis starts |
| `done`, and a different release is in use now | `202`, a new analysis starts |
| `done`, and the same release is still in use | `409 already_analyzed`: "This case already has a result from the models in use." The same models and scans would only repeat it |
| `analyzing` | `200`, the case as it is |

- **A case always shows its newest analysis**, and its status is that analysis's status. So if a rerun fails, the case is `failed`, even when an earlier analysis had a result.
- **Earlier results are one click away.** A link at the bottom of the page, "View previous analysis", opens them.
- **Only analyses with a result are listed there.** Earlier failed or cancelled attempts stay in the database.
- **With no models in use, Rerun isn't offered**, and asking anyway gets `503 analysis_not_available`, as for Start.
- **The reply says what is allowed.** `can_rerun` and `can_change_scans` tell the page which buttons to show. The server still checks each request.

### View a previous analysis

| Request | What it does | Request body | Success |
|---|---|---|---|
| `GET /api/cases/{case_id}/analyses/{analysis_id}` | Returns one analysis of this case | None | `200`, an analysis |

A case gains `previous_analyses`, newest first. It is empty until a rerun:

```json
[
  {
    "id": "c41d7a90-2f6e-4b8e-8a53-6d0f9b1e7c22",
    "release": 1,
    "finished_at": "2027-01-02T09:32:00Z",
    "result": "glioblastoma"
  }
]
```

A previous analysis opens on the same page, with its own steps and outline. A line at the top says "Previous analysis, from release 1", with Show newest as the way back. Its address is `#cases/<case ID>/analyses/<analysis ID>`, so it can be reloaded.

- **The name, status and buttons at the top stay the case's**, so they are about the newest analysis. The page keeps watching that one.
- **After several results, each leads to the one before it.** "View previous analysis" opens the latest earlier result, and the same link there opens the next older one.
- **The last outline never shows over a rerun.** The pictures are hidden until the scan is drawn without it.

| Request | Status | Code | Message |
|---|---|---|---|
| View a previous analysis | `404` | `analysis_not_found` | "We couldn't find this analysis. Go back to the case and open it from there." |
| View a previous analysis | `503` | `storage_unavailable` | "We couldn't open this analysis. Please try again." |

An analysis of another case gets the same `404` as one that doesn't exist.

### User flow: rerun

**Rerun an analysis**

```mermaid
flowchart TD
    A[Click Rerun analysis] --> B[Progress page, steps waiting]
    B -->|Works| C[The new result]
    B -->|Fails or is cancelled| D[What happened, with Rerun]
    C --> E[View previous analysis, at the bottom]
    D --> E
    E --> F[The earlier result, and its release]
```

The link appears only when an earlier analysis has a result.

### Sequence diagrams: rerun

**R1. Rerun on a newer release**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    Note over P: Release 1 gave a result. Release 2 is now in use
    U->>W: Rerun analysis
    W->>A: POST analyze
    rect rgba(128, 128, 128, 0.15)
        Note over A,P: One database step
        A->>P: Lock the case. Which release gave its result?
        P-->>A: Release 1, and release 2 is in use
        A->>P: Save a new analysis, four steps and a job
        A->>P: Set the case to analyzing
    end
    A-->>W: 202 and the case
    W-->>U: Progress page, previous analysis at the bottom
```

**R2. The rerun fails, and they open the earlier result**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    W->>A: GET the case
    A-->>W: Failed, with one previous analysis
    W-->>U: Find tumor didn't finish, with Rerun
    U->>W: View previous analysis
    W->>A: GET that analysis
    A-->>W: Its steps, result and outline address
    W->>A: GET its outline
    A-->>W: The outline
    W-->>U: The earlier result, from release 1
```

## Change scans

| Request | What it does | Request body | Success |
|---|---|---|---|
| `POST /api/cases/{case_id}/change-scans` | Makes the case a draft again, with its four scans still in place | None | `200`, a case |

| The case is | What happens |
|---|---|
| `failed` or `cancelled`, and no analysis ever had a result | It becomes a `draft` |
| `draft` | `200`, the case as it is |
| `analyzing` | `409 case_is_analyzing`: "This case is being analyzed. Cancel the analysis first, then change its scans." |
| Any analysis had a result | `409 case_has_result`: "This case already has a result. Create a new case to use different scans." |
| The change can't be saved | `503 storage_unavailable`: "We couldn't make this case a draft again. Please try again." |

- **An earlier result is checked first**, even while a rerun is being analyzed. Telling someone to cancel it wouldn't help, because the scans still couldn't change.
- **The reply says whether to offer the button**, as `can_change_scans` in every case. The same code decides that and refuses the request, so the two can't disagree. For a draft it is false.
- **The page goes straight to the scans.** It says "Replace the scan that's wrong, then start again." until one of them changes.
- **No result ever depends on a replaced scan**, because a case with a result can't change its scans. So a replaced scan can be deleted straight away.
- **Outlines from the earlier attempts are deleted**, because they belong to the old scans. The attempts stay in the database, with the fingerprints of the scans they used. An outline that can't be deleted at once is left for the daily cleanup.
- **A late worker can't do harm.** Its loan belongs to an analysis that has ended, so nothing it saves is accepted.

### User flow: change scans

**Change the scans and start again**

```mermaid
flowchart TD
    A[Failed or cancelled case] --> B[Click Change scans]
    B --> C[Draft again, all four scans still there]
    C --> D[Replace the wrong scan]
    D --> E[Click Start analysis]
```

### Sequence diagrams: change scans

**S1. Replace one scan after a failure**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant F as File store
    U->>W: Change scans
    W->>A: POST change-scans
    A->>P: Lock the case. Has it ever had a result?
    P-->>A: No
    A->>P: Set it to draft, forget the earlier outlines
    A->>F: Delete those outlines
    A-->>W: 200 and the case
    W-->>U: Draft, with all four scans
    U->>W: Replace the T2 scan
    W->>A: PUT the new T2 scan
    A-->>W: 200 and the scan
    U->>W: Start analysis
    W->>A: POST analyze
    A-->>W: 202 and the case
```

## See the scan and its outline in 3D

An outline is a 3D file, just like a scan. It has the same 240 × 240 × 155 points in the same place in the head. Each point holds 1 for tumor or 0 for not tumor. Because the two line up point for point, the viewer can lay one over the other like tracing paper.

| Request | What it does | Request body | Success |
|---|---|---|---|
| `GET /api/cases/{case_id}/scans/{scan_type}` | Returns one full scan. This is the address it was uploaded to | None | `200`, a `.nii.gz` file |
| `GET /api/cases/{case_id}/analyses/{analysis_id}/outline` | Returns that analysis's outline | None | `200`, a `.nii.gz` file |

- **The server sends the data, and the browser draws it** with NiiVue, a 3D viewer for brain scans. Moving through slices, switching views, and fading or hiding the outline need no more requests.
- **The progress reply says when the outline is ready.** `analysis.outline_url` is null until Find tumor is done, and stays null when no tumor region is detected. Each scan also gains a `file_url`.
- **A new file always has a new address.** An outline's address holds its analysis's ID, and a scan's ends with `?v=` and its own ID. The page downloads again only when the address changes.
- **The page downloads the outline once and holds it while it is open.** The browser is told not to keep a copy (`Cache-Control: no-store`), as with previews, so deleting a case leaves no scan behind.
- **One scan loads first**, T1 with contrast. The others load when someone chooses them. A scan is usually about 4.5 MB, and an outline about 60 KB.
- **An outline outlives a later problem.** If Identify type fails or the analysis is cancelled, a finished outline can still be seen.
- **The patient's left is on our right**, from above and from the front, as in the previews and as doctors see scans. A line under the pictures says so, because most people would expect the opposite.
- **One picture is large, and three are small beside it.** It starts with the view from above. Press a small one, from the front, from the side or in 3D, and it becomes the large one. The slider cuts in the direction of the large picture.
- **The scan gets most of the page**, with the words in a narrow column beside it. On a narrow screen it comes below them.
- **Full screen fills the window by itself**, and the whole screen where the browser allows it. Escape or the same button ends it.
- **The page opens at the slices with the most tumor**, in all three directions. A direction stays where someone moved it. Otherwise the outline could appear where nobody is looking.
- **The scan shows through the outline**, even at full strength.
- **NiiVue loads only when a case shows its scan**, because it is large. The Overview page keeps its own small brain, which draws one prepared sample and can't open a scan.
- **A browser without WebGL2 can't draw in 3D.** The page says so, downloads no scan, and keeps everything else.

### How an outline is saved

1. The worker writes it to `unfinished/`, then moves it into the case's folder under a new ID. Two workers can never write to the same file.
2. In one database step, it confirms that its loan is still the newest and hasn't run out. Then it saves the outline's ID and size, marks Find tumor as done, and adds the type job.
3. If that step is refused, the worker deletes the file. If the worker crashes first, the daily cleanup removes it.
4. If Postgres goes away during that step, nobody can tell whether it was saved. The file stays, and the daily cleanup removes it if no record points to it.

So the page is never given an address with no file behind it. The file goes in `saved/cases/<case ID>/<outline ID>/`, and deleting the case deletes it too.

### Errors: the 3D view

| Request | Status | Code | When |
|---|---|---|---|
| Scan | `404` | `scan_not_found` | The slot is empty, or its file is gone |
| Outline | `404` | `analysis_not_found` | This case has no such analysis, even if another case does |
| Outline | `404` | `outline_not_found` | There is no outline yet, no tumor region was detected, or its file is gone |

The page doesn't show these messages. It says "We couldn't load the scan." or "We couldn't load the outline.", with Try again, and everything else stays.

### User flow: see the outline

**See the scan and its outline**

```mermaid
flowchart TD
    A[Open a case that is being analyzed] --> B[Its scan appears in 3D]
    B --> C{Is Find tumor done?}
    C -->|Not yet| D[Scan only, outline appears by itself later]
    C -->|Yes, found| E[Outline appears over the scan]
    C -->|Yes, none found| F[Scan only, No tumor region detected]
    E --> G[Enlarge a picture, move through slices, switch scans, fade or hide the outline]
```

### Sequence diagrams: see the outline

**V1. The outline is made and saved**

```mermaid
sequenceDiagram
    participant O as Outline worker
    participant F as File store
    participant P as Postgres
    O->>F: Read the four scans
    O->>O: Run the outline model
    O->>F: Save the outline under a new ID
    rect rgba(128, 128, 128, 0.15)
        Note over O,P: One database step
        O->>P: Is my loan still good?
        P-->>O: Yes
        O->>P: Save the outline's ID and size
        O->>P: find_tumor is done, add the type job
    end
```

**V2. The page shows it**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant F as File store
    W->>A: GET the case
    A-->>W: Finding the tumor, outline_url is null
    W->>A: GET the T1 with contrast scan
    A->>F: Read the file
    A-->>W: The scan
    W-->>U: The scan in 3D
    W->>A: GET the case, half a second later
    A-->>W: Find tumor is done, with an outline_url
    W->>A: GET the outline
    A->>F: Read the file
    A-->>W: The outline
    W-->>U: The outline over the scan
    U->>W: Move a slice, or fade the outline
    W-->>U: Redrawn in the browser, no request
```

**V3. The outline won't download**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    W->>A: GET the outline
    A--xW: The connection drops
    W-->>U: Scan only, We couldn't load the outline, Try again
    Note over U,W: Progress and the written result still show
    U->>W: Try again
    W->>A: GET the outline
    A-->>W: The outline
    W-->>U: The outline over the scan
```

**V4. The analysis is cancelled while the outline is being saved**

```mermaid
sequenceDiagram
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    participant F as File store
    O->>F: Save the outline under a new ID
    A->>P: Cancel the analysis
    O->>P: Is my loan still good?
    P-->>O: No, the job is gone
    O->>F: Delete the outline
    Note over P: No outline is recorded, and the case stays cancelled
```

## Workers

- **A worker borrows a job.** It renews the loan every few seconds while it works. If the renewals stop for a minute, the loan runs out and another worker may borrow the job.
- **An unexpected error gives the job back at once**, and so does stopping the worker. The try still counts.
- **Each loan has a number, and only the newest may save.** If a computer sleeps and the first worker wakes up later, its result is refused.
- **A loan that ran out is over**, even if nobody else has borrowed the job since. It can't be renewed or used to save. Otherwise a computer that slept for over a day could record an outline that the daily cleanup had just deleted.
- **Ending an analysis removes its job in the same database step.** That covers done, failed and cancelled. A late worker then has no loan left, so it can't change an analysis that has ended.
- **A job gets three tries.** They cover crashes and unexpected errors. A missing or damaged scan file fails at once, because trying again can't help.
- **Every try starts at the worker's first step.** The scans are checked again, because the files may have changed since.
- **Each job has its own release.** The worker loads that release before it borrows the job, so loading never uses up a loan. It keeps one release loaded at a time.
- **The type job is the outline job, moved to the other queue.** An analysis never has two jobs, and its tries start again from zero.
- **Logs name the kind of error and the line of code**, never its message, because a message could hold patient data.
- **The next worker to look for work fails a job with no tries left.** If the third try crashes, the worker that ran it can't report anything. Without this rule the case would say "Running" forever.
- **A release that won't load fails no case.** The worker logs why, stops taking jobs, and people see that the service isn't responding. The cases behind it in the queue wait too, until the release loads or that case is cancelled.
- **A tumor too small to name gives "Uncertain".** That means an outline smaller than any the type models learned from, which is 8.3 ml among our 774 development patients. The page still shows the outline and its size, and says why there is no type. The limit is saved with the release. "No tumor region detected" is only for an empty outline. The rule is in [ADR 0004](0004-say-uncertain-when-evidence-is-weak.md).
- **One outline, not three regions.** The page shows the whole tumor only, as [ADR 0002](0002-classifiers-use-monai-whole-tumor-outline.md) explains. Regions can come with a later release that has our own outline model.

### When the analysis service isn't responding

Each worker reports that it is alive every few seconds, even in the middle of a long step. The page says the service isn't responding when the worker the case needs next has been silent for a minute. This is always about our computer, the one that runs the workers, never the computer of the person watching.

| What happened | What the person sees |
|---|---|
| The worker isn't running, or has crashed | The message below, until a worker is back |
| Our computer slept and just woke up | Perhaps the message, for a few seconds |
| The person's own computer slept | Nothing unusual. The work carried on, and the page catches up |
| Many cases are ahead | "Waiting to start" |
| A step is taking a long time | The step still says "Running" |

The page says:

> **The analysis service isn't responding**
>
> Your scans are saved. Your analysis will continue when the service is back.

The case stays `analyzing` and `service_responding` is false, so Cancel still works. The reason goes in the server's log.

- **Each kind of worker has one report, and every worker of that kind renews it.** A case can use any of them, so one is enough. Postgres's clock gives the time.
- **Nobody removes a stopped worker's report.** It grows old, and after a minute it no longer counts. So restarting a worker doesn't make the message flash.
- **If no worker has ever reported, the message shows at once.**
- **A worker that can't take jobs stops reporting**, even though its program runs. That happens when a release won't load, or when it can't ask Postgres for jobs. Loading a release for the first time can be slow, so it reports meanwhile.
- **A lost connection is a different message**, in a note at the top. If the connection drops while the service isn't responding, both show. The note says that what is below it is the last progress we know of.

**P1. The worker stops, then comes back**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    O->>P: I'm alive
    Note over O: The worker crashes
    Note over P: A minute passes with no word
    W->>A: GET the case
    A->>P: When did the worker last report?
    A-->>W: Analyzing, service not responding
    W-->>U: The analysis service isn't responding
    O->>P: The worker is back, and borrows the job again
    W->>A: GET the case
    A-->>W: Analyzing, service responding
    W-->>U: Progress again
```

## Alternatives considered

| Alternative | Why not |
|---|---|
| Reply when the analysis is finished | The page would hang for as long as the models take, and a dropped connection would lose the answer. |
| Send the scan IDs in the request | The server would have to check them against the case anyway. |
| Refuse a second Start with an error | After a lost reply, people would see an error for something that worked. |
| Nouns in the addresses, such as `/analyses` and `/draft` | They are the usual style, but these are actions. Naming them after the buttons is easier to follow. |
| Keep the "in use" mark in MLflow | Start couldn't read it and save the analysis in one step. |
| Keep the mark in both places | The two could disagree. |
| Show MONAI's inner regions | Its core means something else. For astrocytoma and oligodendroglioma it marked a core where the hospitals marked none. |
| Hold a database lock for as long as a job runs | A frozen worker would keep the job forever. |
| Show how many cases are ahead | It adds a number people can't act on, and it can go stale or make them worry. |
| Send the outline inside the progress reply | It would be sent again with every answer. |
| Let the server send each change as it happens | It needs a connection held open for every page, and a way back after losing it. Asking twice a second looks the same. |
| Show only what each answer says | A whole analysis can take about a second, so the page would jump from waiting to done. |
| Draw the 3D picture on the server | Every move of a slice would need a request and a wait. |
| Let the browser keep scans and outlines | A deleted case could leave scans behind on the computer. |
| A separate request for progress | It would read the same case, and the page could show a status from one reply beside steps from another. |
| A separate request for Rerun | It would do the same thing: add one analysis to a case. |
| Let each worker use the newest release | The outline and the type could come from different sets of models that were never tested together. |

## How we will verify it

For Start:

- Two starts at the same moment leave one analysis and one job.
- A crash before the save leaves a draft with no analysis and no job.
- Start with a scan missing, or with scans that don't belong together, is refused and saves nothing.
- Changing a scan and starting at the same moment never gives an analysis whose scans differ from the case's.
- Switching releases while a case waits doesn't change that case's release.

For the workers:

- A worker that saves with an old loan, or with one that ran out, changes nothing.
- A cancel and a result saved at the same moment leave one of them, never a mix.
- A third try that crashes ends as a failed case.
- After a crash at any point, the case ends or carries on, and no outline file is left behind. Real workers are killed at each point.
- Two real outline workers clear a queue together, and no model runs twice for one case.
- The page says the service isn't responding after a minute without the worker the case needs, and never because of a long queue or a slow step.

For the 3D view:

- A made-up head with a mark on the patient's left is uploaded, outlined and downloaded. The outline lies exactly on the mark, on the left.
- The same head is looked at in a real browser. The outline covers the mark, on our right. With NiiVue's left and right swapped on purpose, it moves to our left.
- Watching for a minute downloads and draws nothing again.

For Rerun and Change scans:

- A finished case is rerun only when a different release is in use.
- Change scans is refused once the case has a result, even if a later attempt failed or was cancelled.
- Change scans at the same moment as Start, Delete, an upload or a late worker leaves one clear outcome, and no file that nothing needs.

[Analysis.tla](../design-models/Analysis.tla) checks the order of events before any code is written. It mixes two workers, two tabs, two analyses, crashes, sleep, cancels and the daily cleanup.

## Consequences

- This replaces one rule in [ADR 0007](0007-manage-case-scans.md), which keeps every scan an analysis used. Only a case with a result keeps them now, and such a case can't change its scans. So Replace and Remove can always delete the old file.
- Every release must stay on disk while a waiting or running analysis uses it.
- A public version would need a limit on waiting cases.
- Nobody can start an analysis until a release is in use.

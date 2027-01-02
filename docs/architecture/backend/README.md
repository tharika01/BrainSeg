# Backend: the components

This is what happens after someone clicks Start analysis:

```mermaid
flowchart LR
    A[API] --> Q1[[Outline queue]] --> O[Outline worker] --> Q2[[Type queue]] --> T[Type worker]
```

Each part hands over to the next and is then free for other work. Everything they save goes to two places: **Postgres** for records and queues, and the **file store** for scans and pictures.

| Component | Its job | What it never does |
|---|---|---|
| API | Checks each request, reads and saves records, accepts uploads | Runs a model |
| Postgres | Holds the records and both queues | Holds scan files |
| File store | Holds scans, previews and outlines | Decides which file is current |
| Outline worker | Checks the scans and finds the tumor | Talks to the website |
| Type worker | Identifies the type and writes the explanation | Changes the outline |

## Where the code is

Everything is in `backend/src/brainseg/`:

| Folder | What it holds |
|---|---|
| `api/` | The app, who is asking, and one folder for each thing the website asks about: `cases/`, `scans/` and `analyses/` |
| `database/` | The connection to Postgres, the tables and the migrations |
| `file_store/` | Where scan files and pictures are kept |
| `scan_files/` | Checking and cleaning the scan files people add, and reading the hospitals' files we train on |
| `patients/`, `outlines/`, `classify/` | Labels, finding the tumor and training the type models |
| `releases/` | Which numbered set of models is in use, loading its models, the rule that turns two answers into one result (`decision.py`), and the trial and made-up sets for trying the app |
| `workers/` | The programs that run the models, and the queues they take jobs from |
| `tools/` | Commands run by hand, such as `make backup` |

Inside a folder of `api/`, each file has one job:

| File | Its job |
|---|---|
| `routes.py` | The addresses: read the request, call the rules, send the reply |
| `service.py` | The rules, such as "a case can't be deleted while it is being analyzed" |
| `contract.py` | The exact shape of what the website receives |

`scans/` has more files:

| File | Its job |
|---|---|
| `checks.py` | Checks a file and keeps a clean copy. Uploads and the sample patient both start here |
| `uploads.py` | Receives a file without holding up other requests |
| `slot.py` | Fills, empties and shows one slot, with files and records in a safe order |
| `problems.py` | Finds scans that can't be used together |
| `sample.py` | Fills a blank case with the sample patient |
| `cleanup.py` | Deletes files that nothing uses, once a day |

`analyses/` has four more. `of_case.py` gathers what a case's page is told about its analyses. `outline.py` finds and reads an outline to download. `newest.py` finds the analysis each case shows, with the same two questions to Postgres for one case or a whole page of them. `change_scans.py` makes a case a draft again, and says when it can't.

`workers/` has one file for each worker, and the parts they share:

| File | Its job |
|---|---|
| `outline_worker.py` | Checks the scans, finds the tumor and saves the outline |
| `type_worker.py` | Asks both type models, then saves one result and its explanation |
| `explanation.py` | The fixed sentences that explain a result |
| `saved_outline.py` | Reads an analysis's outline and makes sure nothing happened to it |
| `saved_scans.py` | Reads an analysis's four scans and makes sure nothing happened to them |
| `loop.py` | Takes one job after another, and says it is alive for as long as it can |
| `reports.py` | Says that a worker is alive, and tells the API when none is |
| `repeating.py` | Renews loans and sends reports in the background while a model runs |
| `queue.py` | The queue and its loans: borrow, renew, give back, and save only while the loan lasts |
| `running.py` | Changes an analysis that is running. It is the only place that ends one |
| `stopping.py` | Starts a worker as a program, and stops it cleanly |

## Fixed values

The database, API and website share these lists. Any other value is rejected.

| List | Values |
|---|---|
| Case status | `draft`, `analyzing`, `done`, `failed`, `cancelled` |
| Scan type | `t1`, `t1_contrast`, `t2`, `flair` |
| Step | `check_scans`, `find_tumor`, `identify_type`, `explain` |
| Step status | `waiting`, `running`, `done`, `failed`, `skipped`, `cancelled` |
| Analysis status | The same as a case, without `draft` |
| Queue | `outline`, `type` |
| Result | `glioblastoma`, `astrocytoma`, `oligodendroglioma`, `uncertain`, `no_tumor_detected` |
| Reason for uncertain | `models_disagree`, `not_sure_enough`, `too_small` |

## Errors

Every error from every API has the same two fields:

```json
{
  "code": "case_not_found",
  "message": "We couldn't find this case. It may have been deleted."
}
```

The website uses `code` to decide what to do and shows `message` to the person. Messages say what is wrong and what to do next.

Any API can return these. Each ADR lists the errors of its own.

| Status | Code | Message |
|---|---|---|
| 404 | `case_not_found` | "We couldn't find this case. It may have been deleted." |
| 422 | `invalid_request` | "This link doesn't look right. Go back to Cases and open it from there." |
| 500 | `unexpected_error` | "Something went wrong on our side. Please try again." |
| 503 | `storage_unavailable` | Names the action, such as "We couldn't save this scan. Please try again." |

If no reply arrives, the website shows its own message: "We couldn't reach BrainSeg. Check your connection, then try again."

## How a case's status changes

```mermaid
flowchart LR
    D[draft] -->|Start analysis| A[analyzing]
    A -->|finished| E[done]
    A -->|stopped| X[failed or cancelled]
```

| From | What you can do next | New status |
|---|---|---|
| `failed` or `cancelled` | Rerun analysis | `analyzing` |
| `failed` or `cancelled`, and never had a result | Change scans | `draft` |
| `done` | Rerun analysis, when a different release is in use | `analyzing` |

Scans can change only in `draft`. The API enforces this, so a second tab can't change scans the models are reading.

## Records

```mermaid
flowchart LR
    C[Case] --> S[Up to four scans]
    C --> A[One analysis for each start or rerun]
    A --> T[Four steps]
    A --> R[One result]
```

- **A case** is one patient's four scans from a single visit. It stores no patient details.
- **A scan** record says where its file is and holds a fingerprint of the contents, which shows if a file ever changed.
- **An analysis** lists the four scans it used, their fingerprints, and the release chosen when it started. A rerun adds an analysis and keeps the earlier ones.
- **The release in use** is one number in Postgres. Only the owner changes it.

| Table | One row for each |
|---|---|
| `cases`, `scans` | Case, and scan in a slot |
| `analyses` | Start or rerun |
| `analysis_steps` | Step of an analysis |
| `analysis_scans` | Scan an analysis used. It stays after the scan itself is deleted |
| `jobs` | Analysis that waits for a worker or has one |
| `worker_reports` | Kind of worker, with when one last said it was alive |
| `release_in_use` | Never more than one row |

Deleting a case deletes all its rows. [ADR 0008](../../adr/0008-analyze-a-case.md) covers an analysis, its steps, its jobs and the workers that do them.

## The file store

Today the file store is one folder, `data/files/`. Only `file_store/store.py` knows that, so a cloud store can take its place later.

| Inside it | What it holds |
|---|---|
| `saved/cases/<case ID>/<scan ID>/` | One scan's clean copy and its preview |
| `saved/cases/<case ID>/<outline ID>/` | One analysis's outline |
| `unfinished/` | Uploads still arriving or being checked, and outlines being written. Each is deleted when that work ends |

Files move from `unfinished/` to `saved/` in one step, so `saved/` never holds half a file.

**The daily cleanup** runs when the API starts and then once a day. It deletes folders that nothing has changed for a day, when no scan or analysis uses them. They come from a crash, or from a file that couldn't be deleted at the time. Every deletion, here or in a request, first asks `still_needed` in `api/scans/service.py` which files must stay: the scans in a slot, and the outlines an analysis points to. A case with a result can't change its scans, so they never leave their slots.

## Queues and workers

**1. Starting is quick.** The person gets an answer before any model runs.

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant P as Postgres
    W->>A: Start analysis
    A->>P: Save the status and the outline job
    A-->>W: "analyzing"
```

**2. The workers do the slow part**, one after the other. Both are built.

```mermaid
sequenceDiagram
    participant P as Postgres
    participant O as Outline worker
    participant T as Type worker
    P->>O: Outline job
    O->>P: Save the outline and the type job
    P->>T: Type job
    T->>P: Save the result and "done"
```

If no tumor region is detected, the outline worker saves that result and "done" itself, and the type worker isn't needed.

**3. Meanwhile, the website keeps asking** the API for the status, and shows each step as it finishes.

What keeps this reliable:

- **Waking a worker:** Postgres tells the workers as soon as a job is saved (`LISTEN/NOTIFY`). They also check every few seconds, in case they missed it.
- **One job, one worker:** claiming a job locks it, and other workers skip it (`FOR UPDATE SKIP LOCKED`).
- **Crashes:** a worker borrows a job for a minute and keeps renewing the loan. If it stops, the loan runs out and another worker takes the job. A job gets three tries. After that the case is `failed`.
- **No worker there:** workers say they are alive every few seconds. After a minute of silence from the kind a case needs, its page says the analysis service isn't responding.
- **Cancelling:** the status changes at once. If a model is already running, its late result is refused, because its job is gone.
- **More users:** waiting jobs take no API time. Adding workers clears the queue faster, and no code changes.

### Why the queues are in Postgres

| Alternative | Why not |
|---|---|
| Run the models inside the API | One analysis would slow down everyone else's requests, and a restart would lose it. |
| A separate queue, such as RabbitMQ or Redis | Saving an outline and queuing the next step would be two systems. A crash between them leaves a case analyzing forever. Our limit is the graphics card, not the queue. |

## Where files live

Scans, previews and outlines go in a file store that works like a cloud bucket. In version one it is a folder inside `data/`, so patient data stays on this computer. The code reaches it through one small interface, so a real bucket could replace it later. That would change our rule on patient data, so it needs its own decision.

- **Files never change once saved.** Replacing a scan saves and checks the new file, points the slot at it, then deletes the old one. A case with a result can't change its scans, so they are kept with it. If the new file is bad, the old one stays.
- **We keep a clean copy, not the original.** It has our own file name and none of the notes that could name a patient. [ADR 0007](../../adr/0007-manage-case-scans.md) has the details.
- **Each upload also makes a preview.** In a test on 12 of our scans, a middle-slice picture was about 4 KB and took about 0.02 seconds to make. Scan files are usually about 4.5 MB.

| Alternative | Why not |
|---|---|
| Scans inside Postgres | It works, but the database and its backups become bulky and slower to restore. |
| MongoDB | One record holds at most 16 MB, so larger files are split into pieces. It would also be a second database to run. |

## The website's types

The website's TypeScript types are written from the API by `make api-types`. Run it after changing what the API sends. A test fails when they no longer match, so the website and its tests can't drift from the real replies.

## Changing the tables

Each change to the tables is a small file in `backend/src/brainseg/database/migrations/versions/`, called a migration. `make migrate` runs the ones a database hasn't had yet, and `make dev` does that for you.

To add one, change the table in the code, then let Alembic draft the file, with the next number, and read what it wrote:

```bash
cd backend && uv run alembic revision --autogenerate --rev-id 0007 -m "Add a notes column"
```

A test fails when the tables and the migrations don't match.

## Who owns a case

Version one has no login. The server gives every case to one built-in local user and ignores any owner a request tries to set. When login arrives, only the way the server identifies the person changes.

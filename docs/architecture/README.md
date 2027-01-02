# Architecture

How BrainSeg fits together.

| Folder | Start here | Also inside |
|---|---|---|
| `frontend/` | [The user flow](frontend/README.md) through Cases | [Wireframes](frontend/wireframes.md), [Overview page](frontend/overview-page.md) |
| `backend/` | [The components](backend/README.md) behind Cases | [Training pipeline](backend/training-pipeline.md) |

[How we test Cases](testing.md) covers both.

The Overview page, the cases and their scans are built, and the models are trained. **The analysis is being built.** It can be started, watched and rerun, the outline worker finds the tumor, and the type worker identifies its type and explains the result. No release is in use yet. For trying the app there are made-up models, and trial models that find the tumor for real and make up only its type.

## The whole system

```mermaid
flowchart LR
    W[Website] <--> A[API] <--> S[(Storage)] <--> K[Workers]
```

| Part | Its job |
|---|---|
| Website | What people see and click |
| API | Answers the website quickly. It never runs a model |
| Storage | Remembers everything: cases, scans, waiting jobs and results |
| Workers | Separate programs that run the models |

The API and the workers never talk directly. The API leaves a job in storage, and a worker picks it up. That is why a long analysis never holds up someone else's request.

## Case operations

There are three things to manage: the **case**, its **scans**, and its **analysis**. Each has one decision record (ADR) with the user flows, sequence diagrams, requests and error messages. Until it is written, the rows here are only the outline.

| About | Operation | Allowed when the case is | What it does | Design |
|---|---|---|---|---|
| Case | Create | – | Starts a blank case | [ADR 0006](../adr/0006-manage-cases.md) |
| Case | Open | Any status | Shows the scans, progress and result, whichever exist | [ADR 0006](../adr/0006-manage-cases.md) |
| Case | List | Any status | Shows your cases with their status, 10 to a page, newest first | [ADR 0006](../adr/0006-manage-cases.md) |
| Case | Rename | Any status | Changes the name | [ADR 0006](../adr/0006-manage-cases.md) |
| Case | Delete | Any status except Analyzing | Erases the case and its files | [ADR 0006](../adr/0006-manage-cases.md) |
| Scan | Manage scans: add, replace or remove | Draft | Changes one of the four scan slots, or fills them all with the sample patient | [ADR 0007](../adr/0007-manage-case-scans.md) |
| Analysis | Start analysis | Draft, with four good scans | Fixes the scans, queues the work and returns immediately | [ADR 0008](../adr/0008-analyze-a-case.md) |
| Analysis | Cancel | Analyzing | Stops the analysis | [ADR 0008](../adr/0008-analyze-a-case.md) |
| Analysis | Rerun analysis | Failed or Cancelled, or Done when a different release is in use | Starts another analysis of the same case | [ADR 0008](../adr/0008-analyze-a-case.md) |
| Analysis | Change scans | Failed or Cancelled, and never had a result | Makes the case a draft again, so its scans can change | [ADR 0008](../adr/0008-analyze-a-case.md) |

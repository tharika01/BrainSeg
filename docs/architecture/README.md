# Architecture

How BrainSeg fits together.

| Folder | Start here | Also inside |
|---|---|---|
| `frontend/` | [The user flow](frontend/README.md) through Cases | [Wireframes](frontend/wireframes.md), [Overview page](frontend/overview-page.md) |
| `backend/` | [The components](backend/README.md) behind Cases | [Training pipeline](backend/training-pipeline.md) |

The Overview page exists and the models are being trained. **Cases and the analysis are designed here but not built yet.**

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

Each operation is designed in its own session. Its decision record (ADR) then holds the user flows, sequence diagrams and error messages. Until then, its row here is only the outline.

| Operation | Allowed when the case is | What it does | Design |
|---|---|---|---|
| Create | – | Starts a blank case | [ADR 0006](../adr/0006-create-a-case.md) |
| Manage scans: add, replace or remove | Draft | Changes one of the four scan slots, or fills them all with the sample patient | [ADR 0007](../adr/0007-manage-case-scans.md) |
| Open | Any status | Shows the scans, progress and result, whichever exist | To do |
| List | Any status | Shows your cases with their status | To do |
| Rename | Any status | Changes the name | To do |
| Start analysis | Draft, with four good scans | Fixes the scans, queues the work and returns immediately | To do |
| Cancel | Analyzing | Stops the analysis | To do |
| Rerun analysis | Failed or Cancelled, or Done when a newer release is in use | Starts another analysis of the same case | To do |
| Delete | Any status | Erases the case and its files | To do |

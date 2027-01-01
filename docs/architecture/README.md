# Architecture

How BrainSeg fits together. This is the design for Cases and the analysis. **Nothing described here is built yet.**

| Page | What it covers |
|---|---|
| [Frontend](frontend.md) | The user flow: what people see, and where each click leads |
| [Backend](backend.md) | The components, and how a case moves through them |

Model training is separate: see [training pipeline](../training-pipeline.md).

## The whole system

```mermaid
flowchart LR
    U([Person]) --> W[Website]
    W -->|requests| A[API]
    A -->|records and jobs| P[(Postgres)]
    A -->|scan files| F[(File store)]
    P -->|outline jobs| O[Outline worker]
    P -->|type jobs| T[Type worker]
    O --> P
    O --> F
    T --> P
    T --> F
```

The API only does quick work. The models run in separate programs called workers, so a long analysis never holds up someone else's request.

## Case operations

Each operation is designed in its own session. Its decision record (ADR) then holds the user flows, sequence diagrams and error messages. Until then, its row here is only the outline.

| Operation | Allowed when the case is | What it does | Design |
|---|---|---|---|
| Create | – | Starts a blank case | [ADR 0006](../adr/0006-create-a-case.md) |
| Add, replace or remove a scan | Draft | Changes one of the four scan slots | To do |
| Open | Any status | Shows the scans, progress and result, whichever exist | To do |
| List | Any status | Shows your cases with their status | To do |
| Rename | Any status | Changes the name | To do |
| Start analysis | Draft, with four good scans | Fixes the scans, queues the work and returns immediately | To do |
| Cancel | Analyzing | Stops the analysis | To do |
| Rerun analysis | Failed or Cancelled, or Done when a newer release is in use | Starts another analysis of the same case | To do |
| Delete | Any status | Erases the case and its files | To do |

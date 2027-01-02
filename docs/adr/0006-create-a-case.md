# Create a case in one click, with at most one blank

## Problem

Someone who clicks New case should be able to add scans straight away. But creating a case on every click fills the list with empty ones: people double-click, open two tabs, or click and wander off. A slow connection adds another trap, because the case may be created while its reply gets lost.

## Decision

- **One click, no form.** New case creates a draft and opens it with four empty scan slots.
- **At most one blank case per owner.** A blank case is a draft that has never been given a scan or a new name. If one exists, New case opens it instead of making another.
- **The database enforces that limit**, so it holds even when two requests arrive at the same moment.
- **Once used, a case is never blank again**, even if its scans are later removed. Someone who worked on a case should not have it reopened as "new".
- **The name is `case-` and the first six characters of the case's ID**, such as `case-7f3a9c`. It can be renamed at any time, including as a draft. Names may repeat, because the full ID tells cases apart.
- **The server picks the owner.** Until login exists, that is one built-in local user.

### What we will build

`POST /api/cases`, with no request body.

| Reply | When | What comes back |
|---|---|---|
| `201 Created` | A new case was made | The case |
| `200 OK` | A blank case already existed | That case |
| `503 Service Unavailable` | The database can't be reached | The error `storage_unavailable`, and nothing is saved |
| `500 Internal Server Error` | Something unexpected broke | The error `unexpected_error` |

Both successful replies return the full case, so the website can draw the page without asking again. [ADR 0007](0007-manage-case-scans.md) explains the scan fields. Errors use the [shape every API shares](../architecture/backend/README.md#errors).

```json
{
  "id": "7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4",
  "name": "case-7f3a9c",
  "status": "draft",
  "created_at": "2027-01-01T10:15:00Z",
  "scans": [],
  "missing_scans": ["t1", "t1_contrast", "t2", "flair"],
  "scan_problems": [],
  "can_add_sample": true
}
```

What is saved:

| Field | Value | Why |
|---|---|---|
| `id` | A random ID (UUID version 4) | Can't be guessed from another case's address |
| `owner_id` | The built-in local user | Ready for login |
| `name` | `case-` and six characters of the ID | Different in the list without asking for anything |
| `status` | `draft` | The first status |
| `is_blank` | True | Becomes false with the first scan or rename, in the same save |
| `created_at` | The current time, in UTC | Lets the list be sorted |

A unique index on `owner_id`, covering only rows where `is_blank` is true, makes a second blank case impossible. No patient details are stored.

### User flows

**1. New case, when there is no blank one**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: New case
    W->>W: Disable the button, show "Creating…"
    W->>A: POST /api/cases
    A->>P: Insert a blank draft for this owner
    P-->>A: Saved
    A-->>W: 201 and the case
    W-->>U: Case page, Draft, four empty slots
```

**2. New case, when a blank one exists**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: New case
    W->>A: POST /api/cases
    A->>P: Insert a blank draft for this owner
    P-->>A: Nothing inserted, one exists
    A->>P: Read the blank case
    P-->>A: case-7f3a9c
    A-->>W: 200 and that case
    W-->>U: The same blank case
```

**3. Double click, or two tabs at once**

```mermaid
sequenceDiagram
    participant W1 as First click
    participant W2 as Second click
    participant A as API
    participant P as Postgres
    W1->>A: POST /api/cases
    W2->>A: POST /api/cases
    A->>P: Insert, for the first click
    A->>P: Insert, for the second click
    P-->>A: First: saved
    P-->>A: Second: nothing inserted
    A->>P: Read the blank case, for the second click
    A-->>W1: 201 and case-7f3a9c
    A-->>W2: 200 and case-7f3a9c
    Note over W1,W2: Both show the same case
```

If the blank case gets its first scan between the second click's insert and its read, the read finds nothing. The API then tries the insert again.

**4. The case is created but the reply is lost**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: New case
    W->>A: POST /api/cases
    A->>P: Insert a blank draft
    P-->>A: Saved
    A--xW: The connection drops
    W-->>U: Message with Try again
    U->>W: Try again
    W->>A: POST /api/cases
    A->>P: Insert, but one exists
    A-->>W: 200 and the first case
    W-->>U: Case page, with no duplicate
```

**5. The database can't be reached**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: New case
    W->>A: POST /api/cases
    A--xP: No connection
    A-->>W: 503
    W-->>U: Stay on Cases, show the message and Try again
```

**6. Leaving and coming back**

```mermaid
flowchart LR
    N[New case] --> D[Blank draft]
    D -->|Leave, or the session ends| L["Cases list shows it as Draft"]
    L -->|Click it| D
    L -->|New case| D
    D -->|First scan or a new name| K["Ordinary draft"]
    K -->|New case| B["A new blank draft"]
```

### Messages

| Problem | Message |
|---|---|
| The API can't be reached | "We couldn't reach BrainSeg. Check your connection, then try again." |
| `storage_unavailable` | "We couldn't create your case. Please try again." |
| `unexpected_error` | "Something went wrong on our side. Please try again." |

The message appears on the Cases page, and the button works again.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Ask for a name first | It puts a form in front of every case. Renaming is there for those who want it. |
| Save the case only when the first scan arrives | No blank cases at all, but the page would have no address to return to, and two scans added together could create two cases. |
| A one-time code with each request, to recognise repeats | It stops a repeated click, but not a second tab or a click the next day. The one-blank rule covers all three. |
| Only disable the button after a click | It can't see another tab or a lost reply. We still do it, because it shows the click worked. |
| Check for a blank case, then insert | Two requests can both check before either inserts. |
| Delete old blank cases on a schedule | One per person does no harm, and a case shouldn't vanish by itself. |
| Names such as "Case 12" | They need a counter for each person, and gaps appear after deleting. |
| "Untitled case" | Several unnamed drafts would look the same in the list. |

## How we will verify it

Integration tests run against a real Postgres, because the limit lives in its index:

- The first request returns 201 with a draft that has no scans, and its name matches its ID.
- A second request returns 200 with the same case, and the database holds one row.
- Twenty requests at the same moment leave one blank case, and all return its ID.
- After a rename, or after a first scan, the next request makes a new case.
- A draft whose scans were all removed is not reopened as blank.
- Two owners can each have a blank case.
- A request that names an owner still creates the case for the local user.
- With the database stopped, the reply is 503 and nothing is saved.

Website tests:

- New case opens the case page with four empty slots.
- The button is disabled while the request runs.
- Each failure shows its message, and Try again works.

## Consequences

- Repeating a request is always safe, so the website can offer Try again freely.
- Every operation that uses a case for the first time must clear `is_blank`. Forgetting it would reopen someone's work as new, which is why both paths have a test.
- Someone who adds and then removes scans leaves an empty draft that is not blank. They can delete it.
- Six characters allow about 16.8 million names, so two cases may rarely share one. This is harmless, because nothing looks a case up by name.
- Tests need Postgres, on each computer and in GitHub's checks.

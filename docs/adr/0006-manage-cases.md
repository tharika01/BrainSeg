# Manage cases: create, open, list, rename and delete

A **case** and its **scans** are designed separately. This record covers the case itself. [ADR 0007](0007-manage-case-scans.md) covers its scans. Starting an analysis comes next and is not covered here.

## Problem

Someone who clicks New case should be able to add scans straight away. But creating a case on every click fills the list with empty ones: people double-click, open two tabs, or click and wander off. A slow connection adds another trap, because the case may be created while its reply gets lost.

Later they need to find that case again, give it a name they recognise, and erase it for good. A case holds someone's brain scans, so erasing must really erase.

## Decision

**Create**

- **One click, no form.** New case creates a draft and opens it with four empty scan slots.
- **At most one blank case per owner.** A blank case is a draft that has never been given a scan or a new name. If one exists, New case opens it instead of making another.
- **The database enforces that limit**, so it holds even when two requests arrive at the same moment.
- **Once used, a case is never blank again**, even if its scans are later removed. Someone who worked on a case should not have it reopened as "new".
- **The name is `case-` and the first six characters of the case's ID**, such as `case-7f3a9c`. It can be renamed at any time, including as a draft. While a case is being analyzed its own page shows only Cancel, so rename it from the list. Names may repeat, because the full ID tells cases apart.
- **The server picks the owner.** Until login exists, that is one built-in local user.

**Open and list**

- **One address per case, at any status.** A link or a refresh always shows where the case is now.
- **The list shows the newest first, 10 cases to a page**, with numbered pages below.
- **The list sends only what a row needs**, so it stays quick.
- **Each row has Rename and Delete buttons**, a pencil and a trash can, so neither needs the case opened first. They open the same boxes as the case's own page, and the person stays on the list.

**Rename**

- **Allowed at any status.** A name is only a label, so changing it can't affect a result.
- **1 to 80 characters**, after removing spaces at the ends.

**Delete**

- **Allowed at any status except analyzing**, after one confirmation. To delete a case that is being analyzed, cancel the analysis first.
- **It is permanent.** There is no bin, because people need to be able to erase a patient's scans.

### What we will build

| Request | What it does | Request body | Success |
|---|---|---|---|
| `POST /api/cases` | Creates a blank case, or returns the one that exists | None | `201` new or `200` existing, a case |
| `GET /api/cases?page=1` | Lists one page of this owner's cases | None | `200`, a page of cases |
| `GET /api/cases/{case_id}` | Opens a case | None | `200`, a case |
| `PATCH /api/cases/{case_id}` | Renames a case | The new name | `200`, a case |
| `DELETE /api/cases/{case_id}` | Erases a case, its scans and its results | None | `204`, no body |

`case_id` is the full ID. Nobody sends an owner, and another owner's case looks as if it doesn't exist.

**A case** has the same shape wherever it is returned. A new one looks like this:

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

Once scans are added, they appear in `scans`. [ADR 0007](0007-manage-case-scans.md) explains the scan fields. Every status returns these fields. Progress and results will be added to them when we design Start analysis.

**The list** has one short entry per case. This one is shortened to a single entry:

```json
{
  "cases": [
    {
      "id": "7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4",
      "name": "case-7f3a9c",
      "status": "draft",
      "created_at": "2027-01-01T10:15:00Z",
      "scan_count": 2,
      "preview_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1/preview?v=b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11",
      "current_step": null,
      "result": null,
      "made_up": null
    }
  ],
  "page": 1,
  "page_size": 10,
  "total_cases": 23,
  "total_pages": 3
}
```

- `preview_url` is the first scan the case has, in the order T1, T1 with contrast, T2, FLAIR. It is null when there are none.
- `current_step` is the step that is running, or the one that failed or was cancelled. `result` is filled once the case is done. Both use our [fixed values](../architecture/backend/README.md#fixed-values), and both are null for a draft.
- `made_up` says what no real model gave: `everything`, `type` or null. The list then adds "(made up)" to the result.
- `page` is the only query parameter. It starts at 1, and leaving it out means 1. Anything that isn't a whole number from 1 up gets `invalid_request`.
- The server sets the page size, so it can change without changing the website.
- A page past the end returns no cases and the real totals, and the website goes to the last page. This happens when the only case on the last page was just deleted.
- Cases created at the same moment are ordered by ID, so the order never changes between pages.

The page number is in the website's address, as in `#cases?page=2`, so Back and refresh return to the same page.

**Renaming** sends only the name:

```json
{
  "name": "Class demo"
}
```

Line breaks become spaces. Saving the name it already has changes nothing, so a blank case stays blank. If two tabs rename the same case, the last one saved wins.

What is saved for a case:

| Field | Value | Why |
|---|---|---|
| `id` | A random ID (UUID version 4) | Can't be guessed from another case's address |
| `owner_id` | The built-in local user | Ready for login |
| `name` | `case-` and six characters of the ID | Different in the list without asking for anything |
| `status` | `draft` | The first status |
| `is_blank` | True | Becomes false with the first scan or rename, in the same save |
| `created_at` | The current time, in UTC | Lets the list be sorted |

A unique index on `owner_id`, covering only rows where `is_blank` is true, makes a second blank case impossible. No patient details are stored.

### What happens when a case is deleted

1. **Remove the records** of the case, its scans, its analyses and any leftover jobs, in one database step. The step first locks the case and confirms it isn't being analyzed. From here the case is gone.
2. **Delete its files:** scans, previews and outlines.

If a file can't be deleted, the daily cleanup of files without a record tries again. After a cancel, a model may still be finishing. It finds no case, and its result is thrown away. An upload still on its way in another tab gets `case_not_found`, and its file is deleted.

### Errors

Errors use the [shape and the common codes every API shares](../architecture/backend/README.md#errors).

| Request | Status | Code |
|---|---|---|
| Open, rename, delete | `404` | `case_not_found` |
| List, open, rename, delete | `422` | `invalid_request` |
| Rename | `422` | `name_empty`, `name_too_long` |
| Delete | `409` | `case_is_analyzing` |
| All | `500` | `unexpected_error` |
| All | `503` | `storage_unavailable` |

Deleting a case that is already deleted returns `404`. The website treats that as done and goes back to the list.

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

**7. Open the list, then a case**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: Cases
    W->>A: GET /api/cases?page=1
    A->>P: The newest 10 for this owner, and how many there are
    A-->>W: 200 and the page of cases
    W-->>U: One row per case and the page numbers, or "No cases yet"
    U->>W: Click a row
    W->>A: GET the case
    A-->>W: 200 and the case
    W-->>U: The case, wherever it had got to
```

**8. Rename**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    U->>W: Rename, type a name, Save name
    W->>A: PATCH with the name
    alt The name is fine
        A->>P: Save it and clear is_blank
        A-->>W: 200 and the case
        W-->>U: The new name
    else Empty or too long
        A-->>W: 422 and the reason
        W-->>U: The reason, with the typed name kept
    end
```

**9. Delete**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant S as Storage
    U->>W: Delete
    W-->>U: "Delete case-7f3a9c?"
    U->>W: Delete case
    W->>A: DELETE the case
    A->>S: Remove the records, then the files
    A-->>W: 204
    W-->>U: The list, without that case
```

**10. Delete a case that is being analyzed**

```mermaid
flowchart LR
    A[Analyzing: no Delete button] -->|Cancel analysis| C[Cancelled: Delete is back]
    C -->|Delete case| G[Gone]
```

If the analysis was started in another tab, Delete may still look available. The API then answers 409, and the page shows the reason and the running analysis. The list does the same, and its row changes to Analyzing.

**11. The case was deleted in another tab**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    W->>A: Any request for that case
    A-->>W: 404
    W-->>W: Say it may have been deleted, and link to Cases
```

### Messages

| Code or problem | Message |
|---|---|
| The API can't be reached | "We couldn't reach BrainSeg. Check your connection, then try again." |
| `storage_unavailable` | Create: "We couldn't create your case. Please try again." List: "We couldn't load your cases. Please try again." Open: "We couldn't open this case. Please try again." Rename: "We couldn't save the new name. Please try again." Delete: "We couldn't delete this case. Please try again." |
| `unexpected_error` | "Something went wrong on our side. Please try again." |
| `case_not_found` | "We couldn't find this case. It may have been deleted." |
| `invalid_request` | "This link doesn't look right. Go back to Cases and open it from there." |
| `name_empty` | "Type a name for this case." |
| `name_too_long` | "This name is too long. Use 80 characters or fewer." |
| Beside the name field | "Please don't use a patient's real name. 80 characters or fewer." |
| Confirm deleting | "This erases the case, its scans and its results. It can't be undone." |
| `case_is_analyzing` | "This case is being analyzed. Cancel the analysis first, then delete it." |
| On the list's Delete button while analyzing | "To delete this case, cancel the analysis first." |
| No cases yet | "Start one, then add four MRI scans from the same visit." |

A failed action leaves the page as it was, and the button works again.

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
| One record for the case and its scans | They change for different reasons and have different rules. Two shorter records are easier to follow. |
| Rename and delete only in draft | People often name a case once they see its result, and must be able to erase finished cases too. |
| A bin to undo deleting | A patient's scans would stay after someone asked us to erase them. |
| Let Delete stop a running analysis | One click would end work in progress and erase the case. Cancelling first makes both choices deliberate. |
| Send the whole list at once | Fine for ten cases, slow for thousands. |
| A Show more button | Older cases end up far down one long page, and there is no way to return to the same place. |
| Names that must be unique | A naming clash would be one more thing to fix, and the ID already tells cases apart. |

## How we will verify it

[How we test Cases](../architecture/testing.md) explains which checks below become plain-English scenarios and which stay ordinary tests. Before the code, a TLA+ model checks that steps arriving in any order can't leave two blank cases or delete a case that is being analyzed.

Integration tests run against a real Postgres, because the limit lives in its index:

- The first request returns 201 with a draft that has no scans, and its name matches its ID.
- A second request returns 200 with the same case, and the database holds one row.
- Twenty requests at the same moment leave one blank case, and all return its ID.
- After a rename, or after a first scan, the next request makes a new case.
- A draft whose scans were all removed is not reopened as blank.
- Two owners can each have a blank case.
- A request that names an owner still creates the case for the local user.
- With the database stopped, the reply is 503 and nothing is saved.
- The list is newest first, holds only this owner's cases, and is empty for someone new.
- With 23 cases, the pages hold 10, 10 and 3, each case appears once, and the totals are right.
- A page past the end returns no cases and the real totals. Page 0, a negative page and a word get 422.
- A row's scan count and preview match the case, before and after a scan is replaced or removed.
- Opening a case returns it at every status.
- A rename works at every status, removes spaces at the ends, and accepts exactly 80 characters.
- An empty name, a name of only spaces and one of 81 characters are refused, and the old name stays.
- Saving the same name leaves a blank case blank.
- Deleting works at every status except analyzing, and leaves no record, file or job. Other cases are untouched.
- Deleting while analyzing gets 409 and changes nothing. After a cancel, it works.
- When Start and Delete arrive at the same moment, one wins and the other gets a clear answer.
- A file that can't be deleted at first is removed by the cleanup.
- A result that arrives after its case was deleted is thrown away.
- An unknown, deleted or someone else's case gets 404 from every request that takes an ID.

Website tests:

- New case opens the case page with four empty slots.
- The button is disabled while the request runs.
- Each failure shows its message, and Try again works.
- The list shows a row per case, "No cases yet" when empty, and page numbers only when there is more than one page.
- Back, refresh and a shared link keep the page number, and a page past the end goes to the last one.
- While a case is analyzing, its page offers neither Rename nor Delete. On the list, Delete is off and says why.
- Rename keeps what was typed when the name is refused.
- Delete asks first, Keep it changes nothing, and a case that is already gone returns to the list.

## Consequences

- Repeating a request is always safe, so the website can offer Try again freely.
- Every operation that uses a case for the first time must clear `is_blank`. Forgetting it would reopen someone's work as new, which is why both paths have a test.
- Someone who adds and then removes scans leaves an empty draft that is not blank. They can delete it.
- Six characters allow about 16.8 million names, so two cases may rarely share one. This is harmless, because nothing looks a case up by name.
- Tests need Postgres, on each computer and in GitHub's checks.
- The name is the one place someone can type a patient's name. We ask them not to, but can't check it.
- Deleting by mistake can't be undone. The person still has their scans, but would need to run the analysis again.
- If a new case is created while someone is on page 2, the rows move down by one. The next load shows them correctly.
- Searching and sorting the list aren't included. They can be added later without changing these requests.

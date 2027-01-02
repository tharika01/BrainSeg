# Manage a case's scans: add, preview, replace and remove

This record covers the scans inside a case. [ADR 0006](0006-manage-cases.md) covers the case itself.

## Problem

A case needs four scans. People will pick the wrong file, lose their connection halfway, or open the case in two tabs.

Two mistakes are worse because nothing looks broken:

- **A scan unlike the ones our models learned from.** With a different size, spacing or direction, a model may still give an answer, and it can be wrong.
- **A patient's name inside the file.** Scans have free-text notes, and a compressed file can carry its original file name. All 40 of the UCSF scans we sampled did. Renaming the file on disk removes neither.

## Decision

- **Each scan uploads on its own.** All four can run at once, and one failure doesn't affect the others.
- **Adding and replacing are the same request**, so trying again is always safe.
- **Every file is checked during the upload.** A bad file is refused straight away, in plain words.
- **We accept one format for now:** the one our models were trained and tested on.
- **We save a clean copy under our own name**, such as `case-7f3a9c_t1.nii.gz`. The original file name never leaves the person's computer.
- **A replacement takes over only after it passes.** Until then the earlier scan stays.
- **Scans change only while the case is a draft.**
- **Replace and Remove don't ask "are you sure?"** The person still has the original file.
- **The sample patient goes through the real thing:** the same checks, queue and models as any other case. Its result comes from the release in use, so it is made up only while a made-up or trial release is in use, and the page says so.

### What we accept

| Check | Must be |
|---|---|
| File type | One 3D NIfTI scan, `.nii` or `.nii.gz` |
| Size | 240 × 240 × 155 points |
| Spacing | 1 mm between points |
| Direction | The file says which way the head is facing, and it is stored the same way round as our training scans (left, posterior, superior), with no tilt |
| Contents | Complete, with no invalid numbers, and not all one value |
| File size | At most 50 MB, and at most 500 MB unpacked |

All 6,980 scan files in our two datasets have exactly this size, spacing and direction, and none is tilted. Our largest scan file is about 7 MB.

The file's contents decide its type, not its name.

### What we will build

| Request | What it does | Request body | Success |
|---|---|---|---|
| `PUT /api/cases/{case_id}/scans/{scan_type}` | Adds or replaces one scan | The file's raw bytes | `200`, a scan |
| `DELETE /api/cases/{case_id}/scans/{scan_type}` | Empties the slot, even if it already was | None | `204`, no body |
| `GET /api/cases/{case_id}/scans/{scan_type}/preview` | Returns the small picture | None | `200`, a PNG |
| `POST /api/cases/{case_id}/sample-scans` | Fills a blank case with the sample patient | None | `200`, a case |

`case_id` is the full ID. `scan_type` is `t1`, `t1_contrast`, `t2` or `flair`.

**Adding a scan** sends the file itself, not JSON and not a form, because a form normally includes the file's name:

```http
PUT /api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1
Content-Type: application/octet-stream

<the bytes of the .nii or .nii.gz file>
```

**A scan** comes back like this:

```json
{
  "id": "b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11",
  "scan_type": "t1",
  "file_name": "case-7f3a9c_t1.nii.gz",
  "is_sample": false,
  "added_at": "2027-01-01T10:16:00Z",
  "preview_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1/preview?v=b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11",
  "file_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1?v=b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11"
}
```

`preview_url` is the small picture, and `file_url` the full scan for the [3D view](0008-analyze-a-case.md#see-the-scan-and-its-outline-in-3d). Both end with the scan's ID, which is new for every upload. After a replacement the addresses change, so the browser can't keep showing the old picture. The server ignores `v`.

**The case** these scans belong to comes from `GET /api/cases/{case_id}` in [ADR 0006](0006-manage-cases.md). It holds the scans and what stands in the way of starting. Here the same scan was added twice:

```json
{
  "id": "7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4",
  "name": "case-7f3a9c",
  "status": "draft",
  "created_at": "2027-01-01T10:15:00Z",
  "scans": [
    {
      "id": "b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11",
      "scan_type": "t1",
      "file_name": "case-7f3a9c_t1.nii.gz",
      "is_sample": false,
      "added_at": "2027-01-01T10:16:00Z",
      "preview_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1/preview?v=b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11",
      "file_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t1?v=b81c2f0e-6a57-4d0c-8f0e-2f4f0f6c9a11"
    },
    {
      "id": "e4907d3b-1c62-4f7e-a5d8-93b6c2708f15",
      "scan_type": "t2",
      "file_name": "case-7f3a9c_t2.nii.gz",
      "is_sample": false,
      "added_at": "2027-01-01T10:17:00Z",
      "preview_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t2/preview?v=e4907d3b-1c62-4f7e-a5d8-93b6c2708f15",
      "file_url": "/api/cases/7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4/scans/t2?v=e4907d3b-1c62-4f7e-a5d8-93b6c2708f15"
    }
  ],
  "missing_scans": ["t1_contrast", "flair"],
  "scan_problems": [
    {
      "code": "same_scan_twice",
      "scan_types": ["t1", "t2"],
      "message": "You added the same scan to T1 and T2."
    }
  ],
  "can_add_sample": false
}
```

`scan_problems` can hold `same_scan_twice` and `scans_do_not_line_up`. They aren't errors, because each scan was saved. Both are worked out as soon as two scans are in, and each names the scans involved. Two scans line up when none of their corners are half a millimetre or more apart. That forgives only rounding: in both of our datasets, all four scans of every patient sit in exactly the same place. When one scan doesn't line up and all the others do, only that one is named. Otherwise all of them are. Start analysis needs `missing_scans` and `scan_problems` to be empty, and the server checks again when it is pressed.

### Errors

Errors use the [shape and the common codes every API shares](../architecture/backend/README.md#errors). These are the ones added here:

| Request | Status | Code |
|---|---|---|
| Add | `408` | `upload_interrupted` |
| Add, remove | `409` | `not_a_draft` |
| Add | `413` | `too_large` |
| Add | `422` | `not_a_scan`, `damaged`, `not_3d`, `no_position`, `wrong_size`, `wrong_spacing`, `wrong_direction`, `blank` |
| Preview | `404` | `preview_not_found` |
| Sample | `409` | `case_not_blank` |
| Sample | `503` | `sample_unavailable` |

If a scan fails more than one of size, spacing and direction, `code` is the first in that order and `message` lists them all. Nobody should fix one problem only to meet the next.

### What happens to a file

```mermaid
flowchart LR
    T[Temporary file] --> C[Check] --> N[Clean copy and preview] --> S[Save] --> P[Point the slot at it]
```

1. **Receive** it into a temporary file, stopping at the size limit.
2. **Check** it against the table above.
3. **Make a clean copy.** We write a new file with the same stored numbers, scaling and position. A file can hold two positions, and only the one that programs read is kept. Free-text fields, extra blocks and the old compressed name are left out. We also make the preview and a fingerprint.
4. **Save** the copy in a folder named by the full case and scan IDs. Two cases with the same short name can't mix.
5. **Point the slot at it**, in one database step that first locks the case and confirms it is still a draft. The same step clears `is_blank`.
6. **Delete the replaced file.** A removed scan's file is deleted too. No result can depend on either, because a case with a result [can't change its scans](0008-analyze-a-case.md#change-scans). So a result always keeps the four scans it came from.

If anything fails before step 5, the case hasn't changed. Leftover files with no record are cleaned up once they are a day old, so an upload in progress is never touched.

On our scans, reading and checking took about 0.04 seconds and compressing the copy about 0.15, so this fits inside the upload.

**Uploads don't slow anyone else down:**

- The file arrives in pieces, straight into the temporary file. The server never holds a whole upload in memory.
- Checking and compressing run in separate threads, only a few at a time. Inside the API's main loop they would freeze every other request. In a trial with four made-up, full-size scans, others waited up to 1 second that way, and 0.002 seconds with threads.
- An upload that sends nothing for 60 seconds is dropped. A laptop that crashes or loses power can't tell us it has gone.

**Progress is real.** The browser reports how much of the file it has sent, through `XMLHttpRequest`, and the row shows that. At 100% the row says "Checking your scan" until the reply arrives.

What is saved for each scan:

| Field | Why |
|---|---|
| `id` | A new one for each upload, so a replaced scan is never mistaken for the old one |
| `case_id`, `scan_type` | Which slot it fills |
| `fingerprint` | Shows if the file ever changes, and finds the same scan used twice |
| `position` | Shows whether the scans line up, without opening the files |
| `is_sample` | Keeps the sample label while any sample scan is in the case |
| `added_at` | When it was saved, in UTC |

The fingerprint covers the scan's values and position, rounded to a thousandth of a millimetre, so the same scan matches even when it was compressed or rounded differently.

### User flows

**1. Add a scan**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant S as Storage
    U->>W: Choose file
    W->>A: PUT the file
    W-->>U: Uploading, 62%
    A->>A: Check it and make a clean copy
    A->>S: Save the file, then the record
    A-->>W: 200 and the scan
    W->>A: GET the case
    A-->>W: Its scans and what is missing
    W-->>U: Preview and our file name
```

Storage means Postgres for records and the file store for files. After every change the website asks for the case again, so replies that arrive out of order can't leave the page wrong.

**2. The file is refused**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    U->>W: Choose file
    W->>A: PUT the file
    A->>A: Check it: wrong size
    A->>A: Delete the temporary file
    A-->>W: 422 and the reason
    W-->>U: The reason, and Choose file
```

When this was a replacement, the earlier scan is still there and the row says so.

**3. Replace a scan**

```mermaid
sequenceDiagram
    participant W as Website
    participant A as API
    participant S as Storage
    W->>A: PUT the new file
    A->>A: Check it and make a clean copy
    A->>S: Save the new file
    A->>S: Point the slot at it
    A->>S: Delete the old file
    A-->>W: 200 and the new scan
```

**4. Stop, a lost connection or a closed page**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    U->>W: Stop
    W--xA: The upload ends early
    A->>A: Delete the temporary file
    W->>A: GET the case
    A-->>W: The slot as it was
    W-->>U: Empty, or the earlier scan
```

If Stop comes just after the scan was saved, the row shows the new scan. The person can remove it. Once the whole file has gone, the check may still be running, so the page asks again two seconds later.

Opening another BrainSeg page doesn't stop an upload. On returning to the case, the row shows its progress and Stop, or why the file was refused. Closing or reloading the browser tab does stop it, which is why the browser asks first.

Other interruptions end the same way. The slot is either as it was or holds the complete new scan, never half a file:

| What happens | Result |
|---|---|
| The page is reloaded or closed | The upload ends and its temporary file is deleted. Finished scans are still there |
| The person's computer crashes or goes offline | The same, once the upload has been silent for 60 seconds |
| The server crashes | The page shows that the upload didn't finish. The daily cleanup removes any leftover file |

An unfinished file is chosen again from the start. To prevent accidents, the browser asks before the page is closed or reloaded, only while a file is uploading.

**5. Remove a scan**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant S as Storage
    U->>W: Remove
    W->>A: DELETE the scan
    A->>S: Empty the slot, then delete the file
    A-->>W: 204
    W-->>U: "Not added yet"
```

**6. Two tabs**

| What happens | Result |
|---|---|
| Both upload to the same slot | The last to finish wins |
| One starts the analysis while the other uploads | The upload gets 409, its file is deleted, and the page shows the analysis |

**7. The scans don't work together**

```mermaid
flowchart LR
    A[Two or more scans in] --> L{Line up, and all different?}
    L -->|Yes| O[Start once all four are in]
    L -->|No| B[Start stays off, with the reason]
```

The scans are kept. We can name the one that differs, but only the person knows which is wrong.

**8. Use the sample patient**

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant S as Storage
    U->>W: Use the sample patient
    W->>A: POST sample-scans
    A->>A: Same checks and clean copies
    A->>S: Save all four together, or none
    A-->>W: 200 and the case
    W-->>U: Four scans, and the sample notice
```

The person then presses Start analysis, as with any case. The button shows only on a blank case, on a computer that has the sample's scans in `data/`. They are the same patient as on the Overview page. The scans stay in `data/`.

### Messages

| Code or problem | Message |
|---|---|
| `not_a_scan` | "We can't read this file as a scan. Choose a .nii or .nii.gz file." |
| `damaged` | "This file looks damaged or incomplete. Export it again, or choose another." |
| `not_3d` | "This file isn't a single 3D scan. Choose a file with one scan in it." |
| `wrong_size` | "This scan is 512 × 512 × 24 points, but BrainSeg needs 240 × 240 × 155. Choose a version with that size." |
| `wrong_spacing` | "The points in this scan are 0.5 × 0.5 × 5 mm apart, but BrainSeg needs 1 mm in every direction. Choose a version with that spacing." |
| `wrong_direction` | "This scan is stored in a direction BrainSeg can't use yet. Choose a version prepared like your other scans." |
| Size and spacing both wrong | "This scan is 512 × 512 × 24 points, but BrainSeg needs 240 × 240 × 155. Its points are 0.5 × 0.5 × 5 mm apart, but BrainSeg needs 1 mm in every direction. Choose a version with that size and spacing." |
| `no_position` | "This file is missing the details that tell us left from right and top from bottom. Export it again, or choose another." |
| `blank` | "This scan is blank. Choose another file." |
| `too_large` | "This file is too large. The limit is 50 MB, or 500 MB unpacked." |
| `not_a_draft`, while analyzing | "This case is already being analyzed, so its scans can't change." |
| `not_a_draft`, when done | "This case has already been analyzed. Create a new case to use different scans." |
| `not_a_draft`, when failed or cancelled after an earlier result | The same as when done, because Change scans would be refused |
| `not_a_draft`, when failed or cancelled otherwise | "To use different scans in this case, choose Change scans first." |
| `scans_do_not_line_up`, one differs | "FLAIR doesn't line up with your other scans. Use four from the same visit, prepared the same way." |
| `scans_do_not_line_up`, no clear odd one out | "T1 and T2 don't line up with each other. Use four from the same visit, prepared the same way." It names every scan |
| `same_scan_twice` | "You added the same scan to T1 and T2." It names the two rows |
| A failed replacement | The reason, then "Your earlier scan is still here." |
| `upload_interrupted`, or the connection drops | "The upload didn't finish. Check your connection, then try again." |
| `storage_unavailable` | Add: "We couldn't save this scan. Please try again." Remove: "We couldn't remove this scan. Please try again." Sample: "We couldn't add the sample patient. Please try again." |
| `case_not_blank` | "This case has already been used. Create a new case to try the sample patient." |
| `sample_unavailable` | "The sample patient isn't available on this computer." |
| `preview_not_found` | None. The row appears without a picture |
| Any sample scan in the case | "Sample patient. Our models learned from this patient, so this shows how BrainSeg works, not how accurate it is." It ends with the dataset's credit, which its license asks for |

### What comes later

**Warnings about a likely mistake.** A scan may look like the wrong type, or still show the skull. These will be warnings with Replace and Keep it, because our check can be wrong too. If someone keeps the scan, the result page says so. Each warning needs an experiment first, and is added only if it proves reliable. Until then the page says what the scans must be.

**Prepare scans.** Most people can't resize a scan themselves, so BrainSeg should do it. Resizing alone isn't enough: a scan straight from a hospital also needs its skull removed and the four lined up. If we only resized, such a scan would pass our checks and could give a wrong result. So one background step will do all of it and keep the originals. It gets its own experiment and ADR.

It fits behind the same rows and requests. Scans that are refused today for size, spacing or direction would be accepted and prepared.

## Alternatives considered

| Alternative | Why not |
|---|---|
| One upload with all four scans | One bad file or a dropped connection would lose all four. |
| Continue a broken upload where it stopped | Our files are usually about 4.5 MB, so starting again is quick. It is worth building for files of hundreds of MB. |
| Check each upload in a background job | The check takes about 0.2 seconds. The page would have to keep asking for an answer it can have straight away. |
| Check the files only after Start analysis | People would wait in the queue to learn they picked the wrong file. |
| Accept any size and let the model try | We have only tested one format. A wrong answer looks the same as a right one. |
| A Resize button | It asks people to fix something they may not understand, and resizing alone isn't enough. |
| Build Prepare scans first | It can cut away tumor or change the result. We need to measure that before anyone relies on it. |
| Turn a scan to the right direction now | Easy by itself, but such a file has rarely been prepared like our training scans. It belongs with Prepare scans. |
| Keep the original file name | It can contain a patient's name. |
| Name files after the case's own name | People can type anything there, including a patient's name. |
| Only rename the file | Notes inside the file, and the name inside its compression, would stay. |
| Show a ready-made result for the sample | It would look like the models had run when they hadn't. |
| Start the sample by itself | People would miss the step they need for their own scans. |
| Block every change once a sample is added | Not needed. The notice stays while any sample scan is in the case. |

## How we will verify it

[How we test Cases](../architecture/testing.md) explains which checks below become plain-English scenarios and which stay ordinary tests. Before the code, a TLA+ model checks that steps arriving in any order can't leave a slot pointing at a missing file or change scans after an analysis has started.

API tests run against a real Postgres and a temporary file store, using small made-up scans:

- A good `.nii` and a good `.nii.gz` are each saved, and come back with our file name and a preview.
- Each refusal in the table has a file that triggers it, returns its code, and leaves the slot and the store as they were.
- A small compressed file that unpacks past the limit is stopped at the limit.
- After saving, the numbers, scaling and position match the original exactly.
- A made-up name placed in every free-text field, an extra block and the compressed header appears nowhere in the saved file, the database, the replies or the logs.
- A bad replacement keeps the earlier scan. A good one removes the old file, and so does Remove.
- An upload that ends early, or goes silent, leaves no record and no file.
- If the server stops at any step, the slot is as it was or holds the complete new scan, and the cleanup removes leftovers.
- Other requests stay quick while four scans upload and are checked.
- Four uploads at once all succeed. Two to the same slot leave one scan and one file.
- An upload that finishes after the case stops being a draft gets 409.
- The first scan clears `is_blank`, also when that scan is removed later.
- Scans that don't line up, and the same scan in two slots, are reported with the right scans named, and clear once fixed.
- One scan out of line is named alone. With no clear odd one out, all are named.
- A scan with the wrong size and spacing gets one reply that gives both.
- Every error from every request has a `code` and a `message`, including an invalid ID and an unexpected failure.
- A replaced scan comes back with a new ID and a new `preview_url`, which returns the new picture.
- The sample saves all four scans or none, and only into a blank case.
- Another owner's case gets 404.

Website tests:

- Each row shows its own progress, "Checking your scan", error and buttons.
- The browser asks before leaving while a file is uploading, and not otherwise.
- After a reload in the middle of an upload, finished scans are still there and the unfinished slot is as it was.
- Stop, Replace, Remove and Try again work, and a failed replacement still shows the earlier scan.
- After Replace the row shows the new picture, and after Remove it shows none.
- The original file name is never sent.
- Start analysis is off until all four scans are in with no problems, and says why.
- The sample button appears only when it can be used, and its notice stays.

By hand, before calling it done: add four real scans from `data/` and check that the saved copies give the same outline as the originals.

## Consequences

- Most scans straight from a hospital are refused until Prepare scans exists. The page says so before anyone uploads.
- Until the warnings exist, swapping T1 and T1 with contrast isn't caught. In our trial that spoiled the outline without an error, so the experiment for it should come early.
- We don't keep the exact file someone sent, only the clean copy. The image itself is the same.
- People see our file name, not theirs. The row's label and preview show what is in it.
- Cleaning the file can't remove a name typed as the case's own name. Rename asks people not to do that.
- The sample looks better than a new patient would, because our models trained on it. The notice says so.
- Changing models may change what we accept, so the accepted format belongs to the release.

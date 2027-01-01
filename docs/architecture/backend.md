# Backend: the components

```mermaid
flowchart TB
    API["API<br/>checks requests, reads and saves"]
    subgraph PG[Postgres]
        REC["Records<br/>cases, scans, analyses, results"]
        Q1[["Outline queue"]]
        Q2[["Type queue"]]
    end
    FS[("File store<br/>scans, previews, outlines")]
    OW["Outline worker<br/>checks scans, finds the tumor"]
    TW["Type worker<br/>identifies the type, explains"]
    REL["Release in use<br/>the trained models"]

    API --> REC
    API -->|Start analysis| Q1
    API --> FS
    Q1 --> OW
    OW -->|tumor found| Q2
    Q2 --> TW
    OW --> REC
    TW --> REC
    OW <--> FS
    TW <--> FS
    REL --> OW
    REL --> TW
```

| Component | Its job | What it never does |
|---|---|---|
| API | Checks each request, reads and saves records, accepts uploads | Runs a model |
| Postgres | Holds the records and both queues | Holds scan files |
| File store | Holds scans, previews and outlines | Decides which file is current |
| Outline worker | Checks the scans and finds the tumor | Talks to the website |
| Type worker | Identifies the type and writes the explanation | Changes the outline |

## Fixed values

The database, API and website share these lists. Any other value is rejected.

| List | Values |
|---|---|
| Case status | `draft`, `analyzing`, `done`, `failed`, `cancelled` |
| Scan type | `t1`, `t1_contrast`, `t2`, `flair` |
| Step | `check_scans`, `find_tumor`, `identify_type`, `explain` |
| Step status | `waiting`, `running`, `done`, `failed`, `skipped`, `cancelled` |
| Result | `glioblastoma`, `astrocytoma`, `oligodendroglioma`, `uncertain`, `no_tumor_detected` |

## How a case's status changes

```mermaid
stateDiagram-v2
    direction LR
    [*] --> draft: Create
    draft --> analyzing: Start analysis
    analyzing --> done: any result
    analyzing --> failed: something broke
    analyzing --> cancelled: Cancel
    failed --> analyzing: Rerun analysis
    cancelled --> analyzing: Rerun analysis
    done --> analyzing: newer release
    failed --> draft: change scans
    cancelled --> draft: change scans
```

Scans can change only in `draft`. The API enforces this, so a second tab can't change scans the models are reading.

## Records

```mermaid
erDiagram
    OWNER ||--o{ CASE : has
    CASE ||--o{ SCAN : "holds, one per scan type"
    CASE ||--o{ ANALYSIS : "has, one per start or rerun"
    ANALYSIS ||--|{ STEP : "moves through"
    ANALYSIS ||--o| RESULT : "ends in"
```

- **A case** is one patient's four scans from a single visit. It stores no patient details.
- **A scan** record says where its file is and holds a fingerprint of the contents, which shows if a file ever changed.
- **An analysis** lists the exact four files it used and the release that produced it. A rerun adds an analysis and keeps the earlier ones.

The columns are agreed operation by operation.

## Queues and workers

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant P as Postgres
    participant O as Outline worker
    participant T as Type worker

    U->>W: Start analysis
    W->>A: Start
    A->>P: Save "analyzing" and the outline job, together
    A-->>W: "analyzing", straight away
    P-->>O: New job
    O->>P: Claim it
    O->>O: Check scans and find the tumor
    alt Tumor found
        O->>P: Save the outline and the type job, together
        P-->>T: New job
        T->>P: Claim it
        T->>T: Identify the type and explain it
        T->>P: Save the result and "done", together
    else No tumor region detected
        O->>P: Save the result and "done", skip the other steps
    end
    loop While analyzing
        W->>A: What is the status?
        A-->>W: Current step
    end
```

- **Waking a worker:** Postgres tells the workers as soon as a job is saved (`LISTEN/NOTIFY`). They also check every few seconds, in case they missed it.
- **One job, one worker:** claiming a job locks it, and other workers skip it (`FOR UPDATE SKIP LOCKED`).
- **Crashes:** a claimed job whose worker stops responding goes back in the queue, with a limit on retries. After that the case is `failed`.
- **Cancelling:** the status changes at once. If a model is already running, its late result is thrown away.
- **More users:** waiting jobs take no API time. Adding workers clears the queue faster, and no code changes.

### Why the queues are in Postgres

| Alternative | Why not |
|---|---|
| Run the models inside the API | One analysis would slow down everyone else's requests, and a restart would lose it. |
| A separate queue, such as RabbitMQ or Redis | Saving an outline and queuing the next step would be two systems. A crash between them leaves a case analyzing forever. Our limit is the graphics card, not the queue. |

## Where files live

Scans, previews and outlines go in a file store that works like a cloud bucket. In version one it is a folder inside `data/`, so patient data stays on this computer. The code reaches it through one small interface, so a real bucket could replace it later. That would change our rule on patient data, so it needs its own decision.

- **Files never change once saved.** Replacing a scan saves and checks the new file, points the slot at it, then deletes the old one. If the new file is bad, the old one stays.
- **Each upload also makes a preview.** In a test on 12 of our scans, a middle-slice picture was about 4 KB and took about 0.02 seconds to make. Scan files are usually about 4.5 MB.

| Alternative | Why not |
|---|---|
| Scans inside Postgres | It works, but the database and its backups become bulky and slower to restore. |
| MongoDB | One record holds at most 16 MB, so larger files are split into pieces. It would also be a second database to run. |

## Who owns a case

Version one has no login. The server gives every case to one built-in local user and ignores any owner a request tries to set. When login arrives, only the way the server identifies the person changes.

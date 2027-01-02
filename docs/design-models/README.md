# Design models

Small models of our design, written in TLA+. They answer one question: **can things happen in an order that breaks our rules?** They check the design, not the code. [How we test Cases](../architecture/testing.md) explains where they fit.

```bash
make check-design
```

It needs Java 11 or newer and takes about a minute. The first run downloads TLC, the program that checks the models, and confirms its fingerprint.

| Model | Covers | What it mixes |
|---|---|---|
| [Cases.tla](Cases.tla) | [ADR 0006](../adr/0006-manage-cases.md) | Three cases and three tabs that create, use, start and delete, while requests die halfway |
| [Scans.tla](Scans.tla) | [ADR 0007](../adr/0007-manage-case-scans.md) | Three uploads into two slots, and two requests that remove, start or delete, with crashes and the daily cleanup |
| [Analysis.tla](Analysis.tla) | [ADR 0008](../adr/0008-analyze-a-case.md) | Two workers and two tabs on one case that is analyzed twice, with crashes, sleep, cancels and the daily cleanup |

## How a model works

A model has three parts:

1. **The state:** what we keep track of, such as each case's status and the files on disk.
2. **The steps:** everything that can happen next, such as "the upload saves its file" or "the server crashes".
3. **The rules:** what must be true after every step.

TLC starts from the beginning and takes every possible step, then every step after that, until nothing new is left. For scans that is about 150,000 different situations. Nobody could write that many tests.

Here is one step, from `Scans.tla`:

```tla
Save(f) ==
    /\ UploadAt(f, "sending")
    /\ disk' = IF FileBeforeRecord THEN disk \cup {f} ELSE disk
    /\ UploadGoes(f, "check")
    /\ UNCHANGED <<records, lock, click, sweep>>
```

Read it as: "Upload `f` can be saved if it is being sent. Afterwards its file is on the disk, it moves on to the draft check, and nothing else has changed."

| You see | It means |
|---|---|
| `/\` and `\/` | and, or |
| `disk'` | the value of `disk` after the step |
| `\A f \in Files` | for every file |
| `\E f \in Files` | for at least one file |
| `\cup`, `\` | add to a set, take away from a set |
| `#` | is not equal to |
| `[][...]_vars` | true of every step |
| `A ~> B` | whenever A happens, B follows sooner or later |

## Proving that each protection matters

A model that never fails might just be badly written. So the command also runs each model with one protection turned off, and expects one particular rule to break:

| Model | Without this protection | This goes wrong |
|---|---|---|
| Cases | The database refuses a second blank case | Two tabs leave two blank cases |
| Cases | Start and Delete lock the case first | A case is deleted while it is being analyzed |
| Cases | The first use clears "blank" in the same save | New case can open a case someone already used |
| Scans | Every change locks the case first | An upload changes the scans the models are reading |
| Scans | The file is saved before the slot points to it | A slot points to a file that isn't there |
| Scans | The slot is emptied before its file is deleted | The same, after a crash in between |
| Scans | A case with a result can't change its scans | A result can't be traced to its scans |
| Scans | The cleanup leaves uploads in progress alone | It deletes a file just before the slot points to it |
| Scans | The daily cleanup runs | A crash leaves a patient's scan behind for good |
| Analysis | Every request locks the case first | Two tabs start two analyses of one case |
| Analysis | Only the newest loan may save | A slow worker records an outline that is already gone |
| Analysis | A loan runs out without renewals | A crash leaves the case running forever |
| Analysis | A loan that ran out can't save | A worker that slept for days records an outline that is already gone |
| Analysis | Ending an analysis removes its job | A late worker turns a cancelled case into a finished one |
| Analysis | The release is fixed at Start | The outline and the type come from different releases |
| Analysis | The outline and the type job are saved together | A crash in between leaves the case running forever |
| Analysis | A job with no tries left fails its analysis | The same, after the last try crashes |
| Analysis | A case with a result can't change its scans | A result no longer matches the scans beside it |
| Analysis | The daily cleanup runs | A crash leaves a patient's outline behind for good |

The `.cfg` file beside each model names the protections, the rule each one guards, and the size of the setup.

## Reading a failure

A line that starts with `WRONG` names the rule that broke. Below it, TLC lists the shortest story it found, one numbered state at a time. Each state names the step that led to it and shows every value after it. Read the step names first, in order, then look at the last state to see what broke.

Then decide which one is wrong:

- **The design:** fix the ADR and the model together, and add a test for that story.
- **The model:** it doesn't match what the ADR says. Fix the model only.

`TLC could not finish` means the model has a mistake in its text. The message below it gives the line.

## What the models found

| Mistake in the design | The story | The fix |
|---|---|---|
| Remove could delete a scan that an earlier analysis used | Add the scans, start, cancel, choose Change scans, then Remove | Remove follows the same rule as Replace. [ADR 0008](../adr/0008-analyze-a-case.md#change-scans) then made that rule simpler: only a case with a result keeps its scans, and it can't change them. So both always delete the old file |
| Nobody ended an analysis whose last try crashed | The third try crashes, and no worker is left to report it | The next worker that looks for work marks it as failed |
| A worker could use a loan that had run out | It saves an outline, its computer sleeps for over a day, the cleanup deletes the file, and the worker wakes up and records it | A loan that ran out can't be renewed or used to save |

## What they don't cover

- **The code.** It can still get the design wrong, so each rule also has tests against a real database.
- **Bigger setups.** TLC tries everything, but only for the few cases, tabs and files in the `.cfg` file.
- **Every detail in one model.** In the Cases and Scans models an analysis only starts and ends. The Analysis model covers its queue and workers, and treats the four scans as one set.

------------------------------ MODULE Analysis ------------------------------
(* Can workers, crashes, sleep and clicks, in any order, break our rules   *)
(* for an analysis? The rules come from ADR 0008. README.md explains how   *)
(* to read this file. One case is enough: cases share nothing but workers. *)

EXTENDS Naturals

CONSTANTS
    Workers,            \* each can take either job, which is harsher than real life
    Tabs,               \* browser tabs, each sending one request at a time
    LastRun,            \* how many analyses the case may have
    Tries,              \* how many times a job may be borrowed
    NoFile,             \* marks an analysis without an outline
    \* Protections. The checker turns each off to see its rule fail.
    LockCase,           \* a request locks the case before checking it
    LoanNumbers,        \* only the newest loan may save
    LoansRunOut,        \* a loan that isn't renewed ends
    ExpiredCantSave,    \* a loan that ran out can't save, or be renewed
    EndRemovesJob,      \* ending an analysis removes its job in the same step
    FixRelease,         \* both steps use the release chosen at Start
    JobWithOutline,     \* the outline and the type job are saved together
    FailUsedUpJobs,     \* a job with no tries left fails its analysis
    KeepScansOfResults, \* Change scans is refused once a case has a result
    CleanupRuns         \* the daily cleanup exists

VARIABLES
    case,       \* "draft", "started" or "deleted", in the database
    scans,      \* which set of scans the case has. Replacing one makes a new set
    inUse,      \* the release in use, in the database
    newest,     \* the number of the newest analysis, 0 when there is none
    run,        \* each analysis, in the database
    job,        \* each analysis's job in the queue, in the database
    disk,       \* the outline files in the file store
    worker,     \* what each worker does next
    tab         \* what each tab's request has checked, and will change next

vars == <<case, scans, inUse, newest, run, job, disk, worker, tab>>

Runs == 1..LastRun
\* Every try saves its outline under its own ID.
Files == Runs \X (1..Tries)
Requests == {"start", "cancel", "change scans", "delete"}

NoRun == [state |-> "none", scans |-> 0, release |-> 0, outline |-> NoFile,
          outlineBy |-> 0, typedFrom |-> NoFile, typedBy |-> 0]
\* "live" is TRUE while the loan is being renewed.
NewJob(queue) == [queue |-> queue, loan |-> 0, live |-> FALSE]
Resting == [step |-> "idle", run |-> 1, loan |-> 0, release |-> 0, outline |-> NoFile]

Init ==
    /\ case = "draft" /\ scans = 1 /\ inUse = 1 /\ newest = 0
    /\ run = [r \in Runs |-> NoRun]
    /\ job = [r \in Runs |-> NewJob("none")]
    /\ disk = {}
    /\ worker = [w \in Workers |-> Resting]
    /\ tab = [t \in Tabs |-> "idle"]

Running(r) == run[r].state = "running"
RemoveJob(r) == job' = IF EndRemovesJob THEN [job EXCEPT ![r] = NewJob("none")] ELSE job
HasResult == \E r \in Runs : run[r].state = "done"
Recorded == {run[r].outline : r \in Runs} \ {NoFile}

-----------------------------------------------------------------------------
(* A request: lock the case and check it, then change it *)

Allowed(request) ==
    CASE request = "start" ->
            /\ newest < LastRun
            /\ \/ case = "draft"
               \/ case = "started" /\ run[newest].state \in {"failed", "cancelled"}
               \/ /\ case = "started" /\ run[newest].state = "done"
                  /\ run[newest].release # inUse
      [] request = "cancel" -> case = "started" /\ Running(newest)
      [] request = "change scans" ->
            /\ case = "started" /\ run[newest].state \in {"failed", "cancelled"}
            /\ KeepScansOfResults => ~HasResult
      [] request = "delete" ->
            case = "draft" \/ (case = "started" /\ ~Running(newest))

\* With the lock, nobody can act between the check and the change, so they are
\* one step, and a crash in between is as if the request never came. Without
\* the lock they are two steps.
Ready(t, request) ==
    IF LockCase THEN tab[t] = "idle" /\ Allowed(request) ELSE tab[t] = request

Check(t, request) ==
    /\ ~LockCase /\ tab[t] = "idle" /\ Allowed(request)
    /\ tab' = [tab EXCEPT ![t] = request]
    /\ UNCHANGED <<case, scans, inUse, newest, run, job, disk, worker>>

Answer(t) == tab' = [tab EXCEPT ![t] = "idle"]

Start(t) ==
    /\ Ready(t, "start") /\ newest < LastRun
    /\ newest' = newest + 1
    /\ run' = [run EXCEPT ![newest + 1] =
                [NoRun EXCEPT !.state = "running", !.scans = scans, !.release = inUse]]
    /\ job' = [job EXCEPT ![newest + 1] = NewJob("outline")]
    /\ case' = "started"
    /\ Answer(t) /\ UNCHANGED <<scans, inUse, disk, worker>>

Cancel(t) ==
    /\ Ready(t, "cancel")
    /\ run' = [run EXCEPT ![newest].state = "cancelled"]
    /\ RemoveJob(newest)
    /\ Answer(t) /\ UNCHANGED <<case, scans, inUse, newest, disk, worker>>

\* Forgotten outlines are deleted at once, or by the cleanup after a crash.
\* Both are the Cleanup step below, because nothing points at them any more.
ForgetOutlines == run' = [r \in Runs |-> [run[r] EXCEPT !.outline = NoFile]]

ChangeScans(t) ==
    /\ Ready(t, "change scans")
    /\ case' = "draft" /\ ForgetOutlines
    /\ Answer(t) /\ UNCHANGED <<scans, inUse, newest, job, disk, worker>>

Delete(t) ==
    /\ Ready(t, "delete")
    /\ case' = "deleted" /\ ForgetOutlines
    /\ Answer(t) /\ UNCHANGED <<scans, inUse, newest, job, disk, worker>>

RequestStep(t) ==
    Start(t) \/ Cancel(t) \/ ChangeScans(t) \/ Delete(t)

-----------------------------------------------------------------------------
(* A worker: borrow a job, run the model, save *)

Free(r) == Running(r) /\ ~job[r].live /\ job[r].queue # "none"

Borrow(w, r) ==
    /\ worker[w].step = "idle" /\ Free(r) /\ job[r].loan < Tries
    /\ job' = [job EXCEPT ![r].loan = @ + 1, ![r].live = TRUE]
    /\ worker' = [worker EXCEPT ![w] =
            [step |-> job[r].queue, run |-> r, loan |-> job[r].loan + 1,
             release |-> IF FixRelease THEN run[r].release ELSE inUse,
             outline |-> run[r].outline]]
    /\ UNCHANGED <<case, scans, inUse, newest, run, disk, tab>>

\* The last try crashed, so no worker is left to report the failure.
UsedUp(r) ==
    /\ FailUsedUpJobs /\ Free(r) /\ job[r].loan = Tries
    /\ run' = [run EXCEPT ![r].state = "failed"]
    /\ RemoveJob(r)
    /\ UNCHANGED <<case, scans, inUse, newest, disk, worker, tab>>

Queue(w) == IF worker[w].step = "type" THEN "type" ELSE "outline"

MaySave(w) ==
    LET r == worker[w].run IN
    /\ LoanNumbers => job[r].loan = worker[w].loan /\ job[r].queue = Queue(w)
    /\ ExpiredCantSave => job[r].live

Rest(w) == worker' = [worker EXCEPT ![w] = Resting]

\* The outline model found something, and its file is saved.
SaveFile(w) ==
    /\ worker[w].step = "outline"
    /\ disk' = disk \cup {<<worker[w].run, worker[w].loan>>}
    /\ worker' = [worker EXCEPT ![w].step = "record"]
    /\ UNCHANGED <<case, scans, inUse, newest, run, job, tab>>

\* A refused worker deletes its own file.
Record(w) ==
    LET r == worker[w].run IN
    /\ worker[w].step = "record"
    /\ IF MaySave(w)
       THEN /\ run' = [run EXCEPT ![r].outline = <<r, worker[w].loan>>,
                                  ![r].outlineBy = worker[w].release]
            /\ job' = [job EXCEPT ![r] = NewJob(IF JobWithOutline THEN "type" ELSE "none")]
            /\ IF JobWithOutline
               THEN Rest(w)
               ELSE worker' = [worker EXCEPT ![w].step = "add job"]
            /\ UNCHANGED disk
       ELSE /\ disk' = disk \ {<<r, worker[w].loan>>}
            /\ Rest(w) /\ UNCHANGED <<run, job>>
    /\ UNCHANGED <<case, scans, inUse, newest, tab>>

AddJobLate(w) ==
    /\ worker[w].step = "add job"
    /\ job' = [job EXCEPT ![worker[w].run] = NewJob("type")]
    /\ Rest(w) /\ UNCHANGED <<case, scans, inUse, newest, run, disk, tab>>

\* Ends the analysis: with a type, with no tumor region, or as failed.
End(w, changed) ==
    /\ IF MaySave(w)
       THEN run' = [run EXCEPT ![worker[w].run] = changed] /\ RemoveJob(worker[w].run)
       ELSE UNCHANGED <<run, job>>
    /\ Rest(w) /\ UNCHANGED <<case, scans, inUse, newest, disk, tab>>

SaveType(w) ==
    /\ worker[w].step = "type"
    /\ End(w, [run[worker[w].run] EXCEPT !.state = "done",
                  !.typedFrom = worker[w].outline, !.typedBy = worker[w].release])

NoTumorRegion(w) ==
    worker[w].step = "outline" /\ End(w, [run[worker[w].run] EXCEPT !.state = "done"])

\* A missing or damaged scan. Trying again can't help.
DamagedScan(w) ==
    worker[w].step = "outline" /\ End(w, [run[worker[w].run] EXCEPT !.state = "failed"])

\* An unexpected error. The worker hands the job back.
HandBack(w) ==
    /\ worker[w].step \in {"outline", "type", "record"}
    /\ job' = IF MaySave(w) THEN [job EXCEPT ![worker[w].run].live = FALSE] ELSE job
    /\ Rest(w) /\ UNCHANGED <<case, scans, inUse, newest, run, disk, tab>>

Crash(w) ==
    /\ worker[w].step # "idle"
    /\ Rest(w) /\ UNCHANGED <<case, scans, inUse, newest, run, job, disk, tab>>

WorkerStep(w) ==
    \/ SaveFile(w) \/ Record(w) \/ AddJobLate(w) \/ SaveType(w)
    \/ NoTumorRegion(w) \/ DamagedScan(w) \/ HandBack(w) \/ Crash(w)

-----------------------------------------------------------------------------
(* Things nobody does at that moment *)

\* No renewal for a minute. The worker crashed, or its computer is asleep.
\* A sleeping worker wakes up later and carries on with its next step.
RunOut(r) ==
    /\ LoansRunOut /\ job[r].live
    /\ job' = [job EXCEPT ![r].live = FALSE]
    /\ UNCHANGED <<case, scans, inUse, newest, run, disk, worker, tab>>

\* Before the first start these two can't break anything, so they wait for it.
ReplaceScan ==
    /\ newest > 0 /\ case = "draft" /\ scans = 1 /\ scans' = 2
    /\ UNCHANGED <<case, inUse, newest, run, job, disk, worker, tab>>

SwitchRelease ==
    /\ newest > 0 /\ inUse = 1 /\ inUse' = 2
    /\ UNCHANGED <<case, scans, newest, run, job, disk, worker, tab>>

\* A file that no record points at goes once it is over a day old. By then
\* the loan of the worker that saved it has long run out.
Cleanup(f) ==
    /\ CleanupRuns /\ f \in disk \ Recorded
    /\ ~\E w \in Workers :
        /\ worker[w].step = "record" /\ <<worker[w].run, worker[w].loan>> = f
        /\ job[f[1]].live /\ job[f[1]].loan = f[2]
    /\ disk' = disk \ {f}
    /\ UNCHANGED <<case, scans, inUse, newest, run, job, worker, tab>>

Look(r) == UsedUp(r) \/ \E w \in Workers : Borrow(w, r)

Next ==
    \/ \E t \in Tabs : RequestStep(t) \/ \E request \in Requests : Check(t, request)
    \/ \E w \in Workers : WorkerStep(w)
    \/ \E r \in Runs : Look(r) \/ RunOut(r)
    \/ \E f \in Files : Cleanup(f)
    \/ ReplaceScan \/ SwitchRelease

\* A worker's step goes on or dies, some worker always comes back to look
\* for jobs, and the cleanup keeps running.
Spec ==
    /\ Init /\ [][Next]_vars
    /\ \A w \in Workers : WF_vars(WorkerStep(w))
    /\ WF_vars(\E r \in Runs : Look(r))
    /\ WF_vars(\E r \in Runs : RunOut(r))
    /\ WF_vars(\E f \in Files : Cleanup(f))

-----------------------------------------------------------------------------
(* The rules *)

ValuesMakeSense ==
    /\ case \in {"draft", "started", "deleted"}
    /\ newest \in 0..LastRun
    /\ \A r \in Runs :
        /\ run[r].state \in {"none", "running", "done", "failed", "cancelled"}
        /\ run[r].outline \in Files \cup {NoFile}
        /\ job[r].queue \in {"none", "outline", "type"}
        /\ job[r].loan \in 0..Tries
    /\ disk \subseteq Files

OneAnalysisAtATime ==
    \A r \in Runs : Running(r) => r = newest /\ case = "started"

OutlineIsNeverMissing == Recorded \subseteq disk

\* The type was worked out from the very outline the page shows.
\* Deleting a case is the only thing that forgets a result's outline.
TypeMatchesOutline ==
    \A r \in Runs :
        run[r].typedFrom # NoFile /\ case # "deleted" => run[r].typedFrom = run[r].outline

OneReleasePerResult ==
    \A r \in Runs : run[r].typedBy # 0 => run[r].typedBy = run[r].outlineBy

ResultKeepsItsScans ==
    \A r \in Runs : run[r].state = "done" /\ case # "deleted" => run[r].scans = scans

EndedStaysEnded ==
    [][\A r \in Runs :
        run[r].state \in {"done", "failed", "cancelled"} => run'[r].state = run[r].state]_vars

\* "However long you wait, there is always a later moment when..."
AnalysisAlwaysEnds == []<>(\A r \in Runs : ~Running(r))

LeftoversAlwaysGo == []<>(disk \subseteq Recorded)
=============================================================================

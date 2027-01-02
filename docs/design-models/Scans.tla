------------------------------- MODULE Scans -------------------------------
(* Can uploads, clicks and crashes, in any order, break our rules for      *)
(* scans? The rules come from ADR 0007. README.md explains how to read     *)
(* this file. One case is enough: no scan is shared between cases.         *)

CONSTANTS
    Slots,              \* the rows of a case, such as T1
    Files,              \* scan files. Each is uploaded once, under its own ID
    Clicks,             \* requests that remove, start, change scans or delete
    NoFile,             \* marks an empty slot
    Nobody,             \* marks a case that no request has locked
    \* Protections. The checker turns each off to see its rule fail.
    LockCase,           \* a request locks the case before checking it
    FileBeforeRecord,   \* a file is saved before a slot points to it
    RecordBeforeFile,   \* a slot is emptied before its file is deleted
    KeepScansOfResults, \* Change scans is refused once a case has a result
    CleanupWaits,       \* the cleanup leaves files of uploads in progress
    CleanupRuns         \* the daily cleanup exists

VARIABLES
    status,     \* the case's status in the database
    slots,      \* the file each slot points to, in the database
    reading,    \* the files a running analysis reads
    results,    \* the files that any result of this case came from
    disk,       \* the files in the file store
    lock,       \* which request has locked the case
    upload,     \* what each upload does next
    click,      \* what each click's request does next
    sweep       \* the file the cleanup has decided to delete

records == <<status, slots, reading, results>>
vars == <<status, slots, reading, results, disk, lock, upload, click, sweep>>

\* A file is needed only while a slot points to it. The rules below check that
\* this is enough for a running analysis and for every result.
InSlots == {slots[s] : s \in Slots} \ {NoFile}

\* Finished work forgets its details, so TLC has fewer situations to visit.
Rest(step) == [step |-> step, slot |-> CHOOSE s \in Slots : TRUE, old |-> NoFile]
Idle == [step |-> "idle", slot |-> CHOOSE s \in Slots : TRUE, files |-> {}]

Init ==
    /\ status = "draft"
    /\ slots = [s \in Slots |-> NoFile]
    /\ reading = {}
    /\ results = {}
    /\ disk = {}
    /\ lock = Nobody
    /\ upload = [f \in Files |-> Rest("new")]
    /\ click = [c \in Clicks |-> Idle]
    /\ sweep = NoFile

Locked(who) == IF LockCase THEN who ELSE Nobody

-----------------------------------------------------------------------------
(* An upload: send, save, check, point the slot at it, tidy up *)

UploadAt(f, step) == upload[f].step = step
UploadGoes(f, step) == upload' = [upload EXCEPT ![f].step = step]
UploadEnds(f) == upload' = [upload EXCEPT ![f] = Rest("over")]

\* Receiving, checking and cleaning happen in a temporary file, so the
\* file store and the database don't change yet.
Send(f, s) ==
    /\ UploadAt(f, "new")
    /\ upload' = [upload EXCEPT ![f] = [step |-> "sending", slot |-> s, old |-> NoFile]]
    /\ UNCHANGED <<records, disk, lock, click, sweep>>

Save(f) ==
    /\ UploadAt(f, "sending")
    /\ disk' = IF FileBeforeRecord THEN disk \cup {f} ELSE disk
    /\ UploadGoes(f, "check")
    /\ UNCHANGED <<records, lock, click, sweep>>

CheckDraft(f) ==
    /\ UploadAt(f, "check") /\ lock = Nobody
    /\ IF status = "draft"
       THEN UploadGoes(f, "point") /\ lock' = Locked(f)
       ELSE UploadGoes(f, "discard") /\ UNCHANGED lock
    /\ UNCHANGED <<records, disk, click, sweep>>

Point(f) ==
    LET s == upload[f].slot IN
    /\ UploadAt(f, "point") /\ status # "deleted"
    /\ slots' = [slots EXCEPT ![s] = f]
    /\ upload' = [upload EXCEPT ![f].step = IF FileBeforeRecord THEN "tidy" ELSE "save late",
                                ![f].old = slots[s]]
    /\ lock' = Nobody
    /\ UNCHANGED <<status, reading, results, disk, click, sweep>>

SaveLate(f) ==
    /\ UploadAt(f, "save late")
    /\ disk' = disk \cup {f}
    /\ UploadGoes(f, "tidy")
    /\ UNCHANGED <<records, lock, click, sweep>>

\* Delete the file this one replaced.
Tidy(f) ==
    /\ UploadAt(f, "tidy")
    /\ disk' = disk \ {upload[f].old}
    /\ UploadEnds(f)
    /\ UNCHANGED <<records, lock, click, sweep>>

\* The case is no longer a draft, so the upload is refused.
Discard(f) ==
    /\ UploadAt(f, "discard")
    /\ disk' = disk \ {f}
    /\ UploadEnds(f)
    /\ UNCHANGED <<records, lock, click, sweep>>

\* Stop, a closed page, a lost connection or a server crash, at any moment.
\* The database undoes unfinished work. Files stay where they are.
UploadDies(f) ==
    /\ upload[f].step \notin {"new", "over"}
    /\ UploadEnds(f)
    /\ lock' = IF lock = f THEN Nobody ELSE lock
    /\ UNCHANGED <<records, disk, click, sweep>>

UploadStep(f) ==
    \/ Save(f) \/ CheckDraft(f) \/ Point(f) \/ SaveLate(f)
    \/ Tidy(f) \/ Discard(f) \/ UploadDies(f)

-----------------------------------------------------------------------------
(* A click: check the case, change the records, then delete files *)

ClickAt(c, step) == click[c].step = step

Check(c, step, s, files) ==
    /\ ClickAt(c, "idle") /\ lock = Nobody
    /\ lock' = Locked(c)
    /\ click' = [click EXCEPT ![c] = [step |-> step, slot |-> s, files |-> files]]
    \* Without the protection, files go first.
    /\ disk' = IF RecordBeforeFile THEN disk ELSE disk \ files
    /\ UNCHANGED <<records, upload, sweep>>

CheckRemove(c, s) ==
    status = "draft" /\ slots[s] # NoFile /\ Check(c, "remove", s, {slots[s]})

CheckStart(c) ==
    /\ status \in {"draft", "stopped", "done"}
    /\ \A s \in Slots : slots[s] # NoFile
    /\ Check(c, "start", click[c].slot, {})

\* Change scans. A later attempt can fail, so what counts is any earlier result.
CheckChange(c) ==
    /\ status \in {"stopped", "done"}
    /\ KeepScansOfResults => results = {}
    /\ Check(c, "change", click[c].slot, {})

CheckDelete(c) ==
    status \notin {"analyzing", "deleted"} /\ Check(c, "delete", click[c].slot, InSlots)

ClickGoes(c, step) == click' = [click EXCEPT ![c].step = step]
ClickEnds(c) == click' = [click EXCEPT ![c] = Idle]

Remove(c) ==
    /\ ClickAt(c, "remove")
    /\ slots' = [slots EXCEPT ![click[c].slot] = NoFile]
    /\ lock' = Nobody /\ ClickGoes(c, "files")
    /\ UNCHANGED <<status, reading, results, disk, upload, sweep>>

\* Start, or rerun. The analysis remembers exactly which files it uses.
Start(c) ==
    /\ ClickAt(c, "start")
    /\ status' = IF status = "deleted" THEN status ELSE "analyzing"
    /\ reading' = InSlots
    /\ lock' = Nobody /\ ClickEnds(c)
    /\ UNCHANGED <<slots, results, disk, upload, sweep>>

\* The four scans stay in their slots, so no file goes.
Change(c) ==
    /\ ClickAt(c, "change")
    /\ status' = IF status = "deleted" THEN status ELSE "draft"
    /\ lock' = Nobody /\ ClickEnds(c)
    /\ UNCHANGED <<slots, reading, results, disk, upload, sweep>>

Delete(c) ==
    /\ ClickAt(c, "delete")
    /\ status' = "deleted"
    /\ slots' = [s \in Slots |-> NoFile]
    /\ reading' = {} /\ results' = {}
    /\ lock' = Nobody /\ ClickGoes(c, "files")
    /\ UNCHANGED <<disk, upload, sweep>>

DeleteFiles(c) ==
    /\ ClickAt(c, "files")
    /\ disk' = disk \ click[c].files
    /\ ClickEnds(c)
    /\ UNCHANGED <<records, lock, upload, sweep>>

ClickDies(c) ==
    /\ ~ClickAt(c, "idle")
    /\ ClickEnds(c)
    /\ lock' = IF lock = c THEN Nobody ELSE lock
    /\ UNCHANGED <<records, disk, upload, sweep>>

ClickStep(c) ==
    \/ Remove(c) \/ Start(c) \/ Change(c) \/ Delete(c)
    \/ DeleteFiles(c) \/ ClickDies(c)

-----------------------------------------------------------------------------
(* Things nobody clicks at that moment *)

\* The analysis ends with a result, or it fails or is cancelled.
EndAnalysis(hasResult) ==
    /\ status = "analyzing" /\ lock = Nobody
    /\ status' = IF hasResult THEN "done" ELSE "stopped"
    /\ results' = IF hasResult THEN results \cup reading ELSE results
    /\ reading' = {}
    /\ UNCHANGED <<slots, disk, lock, upload, click, sweep>>

\* The daily cleanup finds a file without a record, then deletes it. "Over a
\* day old" is modelled as "its upload is over".
FindLeftover(f) ==
    /\ CleanupRuns /\ sweep = NoFile
    /\ f \in disk \ InSlots
    /\ CleanupWaits => UploadAt(f, "over")
    /\ sweep' = f
    /\ UNCHANGED <<records, disk, lock, upload, click>>

SweepLeftover ==
    /\ sweep # NoFile
    /\ disk' = disk \ {sweep} /\ sweep' = NoFile
    /\ UNCHANGED <<records, lock, upload, click>>

Cleanup == SweepLeftover \/ \E f \in Files : FindLeftover(f)

Next ==
    \/ \E f \in Files : UploadStep(f) \/ \E s \in Slots : Send(f, s)
    \/ \E c \in Clicks :
        \/ ClickStep(c) \/ CheckStart(c) \/ CheckChange(c) \/ CheckDelete(c)
        \/ \E s \in Slots : CheckRemove(c, s)
    \/ EndAnalysis(TRUE) \/ EndAnalysis(FALSE) \/ Cleanup

\* Work that has begun goes on or dies, and the cleanup keeps coming back.
Spec ==
    /\ Init /\ [][Next]_vars
    /\ \A f \in Files : WF_vars(UploadStep(f))
    /\ \A c \in Clicks : WF_vars(ClickStep(c))
    /\ WF_vars(Cleanup)

-----------------------------------------------------------------------------
(* The rules *)

ValuesMakeSense ==
    /\ status \in {"draft", "analyzing", "stopped", "done", "deleted"}
    /\ slots \in [Slots -> Files \cup {NoFile}]
    /\ reading \cup results \subseteq Files
    /\ disk \subseteq Files
    /\ lock \in Files \cup Clicks \cup {Nobody}

SlotNeverPointsAtMissingFile == InSlots \subseteq disk

RunningAnalysisKeepsItsFiles == reading \subseteq disk

ResultKeepsItsFiles == results \subseteq disk

ScansNeverChangeWhileAnalyzing ==
    [][status = "analyzing" => slots' = slots]_vars

\* Nothing about a patient stays behind once it isn't needed.
LeftoversAlwaysGo ==
    \A f \in Files : f \in disk \ InSlots ~> f \notin disk \ InSlots
=============================================================================

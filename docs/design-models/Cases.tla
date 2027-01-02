------------------------------- MODULE Cases -------------------------------
(* Can two tabs, acting in any order, break our rules for cases?           *)
(* The rules come from ADR 0006. README.md explains how to read this file. *)
(* One owner is enough: the rules never involve two owners' cases at once. *)

CONSTANTS
    Ids,                \* the cases that could exist
    Tabs,               \* browser tabs, each sending one request at a time
    Nobody,             \* marks a case that no request has locked
    \* Protections. The checker turns each off to see its rule fail.
    OneBlankIndex,      \* the database refuses a second blank case
    LockCase,           \* Start and Delete lock the case before checking it
    ClearBlankAtOnce    \* the first use clears "blank" in the same save

VARIABLES
    status,     \* each case's status in the database
    blank,      \* each case's is_blank in the database
    used,       \* TRUE once someone has renamed a case or added a scan to it
    lock,       \* which tab's request has locked each case
    tab         \* what each tab's request does next, and to which case

vars == <<status, blank, used, lock, tab>>

\* "stopped" stands for done, failed and cancelled: the rules treat them alike.
Statuses == {"unused", "draft", "analyzing", "stopped", "deleted"}
Steps == {"idle", "insert", "read", "retry", "clear", "start", "delete"}

Exists(c) == status[c] \notin {"unused", "deleted"}
BlankCases == {c \in Ids : Exists(c) /\ blank[c]}

Init ==
    /\ status = [c \in Ids |-> "unused"]
    /\ blank = [c \in Ids |-> FALSE]
    /\ used = [c \in Ids |-> FALSE]
    /\ lock = [c \in Ids |-> Nobody]
    /\ tab = [t \in Tabs |-> [step |-> "idle", case |-> CHOOSE c \in Ids : TRUE]]

Go(t, step, c) == tab' = [tab EXCEPT ![t] = [step |-> step, case |-> c]]
Finish(t) == tab' = [tab EXCEPT ![t].step = "idle"]
At(t, step) == tab[t].step = step

-----------------------------------------------------------------------------
(* New case *)

Insert(t) ==
    \E c \in Ids :
        /\ status[c] = "unused"
        /\ status' = [status EXCEPT ![c] = "draft"]
        /\ blank' = [blank EXCEPT ![c] = TRUE]
        /\ Finish(t)
        /\ UNCHANGED <<used, lock>>

\* With the index, looking and inserting are one step. Without it, another
\* tab can act between the two.
NewCase(t) ==
    /\ At(t, "idle") \/ At(t, "retry")
    /\ IF BlankCases # {}
       THEN Go(t, "read", tab[t].case) /\ UNCHANGED <<status, blank, used, lock>>
       ELSE IF OneBlankIndex
       THEN Insert(t)
       ELSE Go(t, "insert", tab[t].case) /\ UNCHANGED <<status, blank, used, lock>>

InsertWithoutIndex(t) == At(t, "insert") /\ Insert(t)

\* The blank case may have been used since. Then the insert is tried again.
ReadBlank(t) ==
    /\ At(t, "read")
    /\ IF BlankCases # {} THEN Finish(t) ELSE Go(t, "retry", tab[t].case)
    /\ UNCHANGED <<status, blank, used, lock>>

-----------------------------------------------------------------------------
(* Rename, or add the first scan *)

Use(t, c) ==
    /\ At(t, "idle") /\ Exists(c) /\ lock[c] = Nobody
    /\ used' = [used EXCEPT ![c] = TRUE]
    /\ IF ClearBlankAtOnce
       THEN blank' = [blank EXCEPT ![c] = FALSE] /\ Finish(t)
       ELSE Go(t, "clear", c) /\ UNCHANGED blank
    /\ UNCHANGED <<status, lock>>

ClearBlankLater(t) ==
    /\ At(t, "clear")
    /\ blank' = [blank EXCEPT ![tab[t].case] = FALSE]
    /\ Finish(t)
    /\ UNCHANGED <<status, used, lock>>

-----------------------------------------------------------------------------
(* Start (or rerun) and Delete: check the case, then change it *)

Check(t, c, next) ==
    /\ At(t, "idle") /\ lock[c] = Nobody
    /\ lock' = IF LockCase THEN [lock EXCEPT ![c] = t] ELSE lock
    /\ Go(t, next, c)
    /\ UNCHANGED <<status, blank, used>>

Change(t, step, new) ==
    LET c == tab[t].case IN
    /\ At(t, step)
    /\ status' = IF Exists(c) THEN [status EXCEPT ![c] = new] ELSE status
    /\ lock' = [lock EXCEPT ![c] = Nobody]
    /\ Finish(t)
    /\ UNCHANGED <<blank, used>>

CheckStart(t, c) == status[c] \in {"draft", "stopped"} /\ ~blank[c] /\ Check(t, c, "start")
Start(t) == Change(t, "start", "analyzing")

CheckDelete(t, c) == Exists(c) /\ status[c] # "analyzing" /\ Check(t, c, "delete")
Delete(t) == Change(t, "delete", "deleted")

-----------------------------------------------------------------------------
(* Things nobody clicks at that moment *)

\* The analysis finishes, fails or is cancelled.
EndAnalysis(c) ==
    /\ status[c] = "analyzing" /\ lock[c] = Nobody
    /\ status' = [status EXCEPT ![c] = "stopped"]
    /\ UNCHANGED <<blank, used, lock, tab>>

\* Change scans, after a failed or cancelled analysis.
BackToDraft(c) ==
    /\ status[c] = "stopped" /\ lock[c] = Nobody
    /\ status' = [status EXCEPT ![c] = "draft"]
    /\ UNCHANGED <<blank, used, lock, tab>>

\* The request dies halfway. The database undoes it and frees the lock.
\* A reply lost on its way back needs no step: the work was already saved.
Die(t) ==
    /\ ~At(t, "idle")
    /\ lock' = [c \in Ids |-> IF lock[c] = t THEN Nobody ELSE lock[c]]
    /\ Finish(t)
    /\ UNCHANGED <<status, blank, used>>

Next ==
    \/ \E t \in Tabs :
        \/ NewCase(t) \/ InsertWithoutIndex(t) \/ ReadBlank(t)
        \/ ClearBlankLater(t) \/ Start(t) \/ Delete(t) \/ Die(t)
        \/ \E c \in Ids : Use(t, c) \/ CheckStart(t, c) \/ CheckDelete(t, c)
    \/ \E c \in Ids : EndAnalysis(c) \/ BackToDraft(c)

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* The rules *)

ValuesMakeSense ==
    /\ status \in [Ids -> Statuses]
    /\ blank \in [Ids -> BOOLEAN]
    /\ used \in [Ids -> BOOLEAN]
    /\ lock \in [Ids -> Tabs \cup {Nobody}]
    /\ tab \in [Tabs -> [step : Steps, case : Ids]]

NeverTwoBlankCases == \A c, d \in BlankCases : c = d

UsedCaseIsNeverBlank == \A c \in Ids : Exists(c) /\ used[c] => ~blank[c]

NeverDeletedWhileAnalyzing ==
    [][\A c \in Ids : status[c] = "analyzing" => status'[c] # "deleted"]_vars

DeletedStaysDeleted ==
    [][\A c \in Ids : status[c] = "deleted" => status'[c] = "deleted"]_vars
=============================================================================

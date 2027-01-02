import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useCaseChange } from './useCaseChange.ts'
import { useStart } from './useStart.ts'
import './rerun.css'

interface Props {
  shownCase: Case
  onStarted: (started: Case) => void
  onScansCanChange: (draft: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** A rerun is the same request as Start. The API uses the scans in the case and the models in use. */
function RerunButton({ shownCase, onStarted, onRefused }: Props) {
  const { start, isStarting, refusal } = useStart({ caseId: shownCase.id, onStarted, onRefused })
  return (
    <>
      {/* Not disabled while it starts, because that would drop the keyboard focus. */}
      <button
        type="button"
        className={shownCase.status === 'done' ? 'button' : 'button main-button'}
        aria-disabled={isStarting}
        onClick={() => !isStarting && void start()}
      >
        {isStarting ? 'Starting…' : 'Rerun analysis'}
      </button>
      {/* Not an alert: this sits in a part of the page that is read aloud whenever it changes. */}
      {refusal && <p className="refused">{refusal}</p>}
    </>
  )
}

/** Makes the case a draft again, with its four scans still in place. */
function ChangeScansButton({ shownCase, onScansCanChange, onRefused }: Omit<Props, 'onStarted'>) {
  const path = `/api/cases/${shownCase.id}/change-scans`
  const { change, isChanging, refusal } = useCaseChange({
    path,
    onChanged: onScansCanChange,
    onRefused,
  })
  return (
    <>
      {/* Not disabled while it waits, because that would drop the keyboard focus. */}
      <button
        type="button"
        className="button"
        aria-disabled={isChanging}
        onClick={() => !isChanging && void change()}
      >
        {isChanging ? 'Changing…' : 'Change scans'}
      </button>
      {/* Not an alert: this sits in a part of the page that is read aloud whenever it changes. */}
      {refusal && <p className="refused">{refusal}</p>}
    </>
  )
}

/** What can be done once an analysis has ended. The API says what is allowed. */
export function WhatNext(props: Props) {
  const { can_rerun: canRerun, can_change_scans: canChangeScans, status } = props.shownCase
  if (!canRerun && !canChangeScans) {
    return null
  }
  const buttons = (
    <div className="next-buttons">
      {canRerun && <RerunButton {...props} />}
      {canChangeScans && <ChangeScansButton {...props} />}
    </div>
  )
  // A finished case already has its answer, so it also says why running it again makes sense.
  return status === 'done' ? (
    <div className="side-note">
      <p>Different models are in use now. You can run this case again with them.</p>
      {buttons}
    </div>
  ) : (
    buttons
  )
}

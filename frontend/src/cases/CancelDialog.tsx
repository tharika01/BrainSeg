import { useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { Dialog } from './Dialog.tsx'
import { mayHaveWorked } from './refusals.ts'

interface Props {
  caseId: string
  /** The case as it is now: cancelled, or finished if that came first. */
  onEnded: (ended: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
  onClose: () => void
}

/** Ask once before stopping an analysis. It closes when the page learns that the analysis ended. */
export function CancelDialog({ caseId, onEnded, onRefused, onClose }: Props) {
  const [isCancelling, setIsCancelling] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()
  const keepGoing = useRef<HTMLButtonElement>(null)

  // The browser would focus the first button, and a second press of Enter would cancel.
  // Cancelling turns both buttons off, so after a failure the focus has to be put back too.
  useEffect(() => {
    if (!isCancelling) {
      keepGoing.current?.focus()
    }
  }, [isCancelling])

  const cancel = async () => {
    setIsCancelling(true)
    setFailure(undefined)
    try {
      onEnded(await send<Case>(`/api/cases/${caseId}/cancel`, { method: 'POST' }))
    } catch (error) {
      if (error instanceof RequestFailure) {
        // With BrainSeg out of reach, asking for the case would only fail a second time.
        if (!mayHaveWorked(error)) {
          await onRefused(error)
        }
        setFailure(error)
      }
      setIsCancelling(false)
    }
  }

  return (
    <Dialog title="Cancel this analysis?" isBusy={isCancelling} onClose={onClose}>
      <p>It stops now. Your scans stay in the case, and you can rerun it later.</p>
      <p className="refused" role="alert">
        {failure?.message}
      </p>
      <div className="dialog-buttons">
        <button
          type="button"
          className="button danger-button"
          disabled={isCancelling}
          onClick={() => void cancel()}
        >
          {isCancelling ? 'Cancelling…' : 'Cancel analysis'}
        </button>
        <button
          ref={keepGoing}
          type="button"
          className="button"
          disabled={isCancelling}
          onClick={onClose}
        >
          Keep going
        </button>
      </div>
    </Dialog>
  )
}

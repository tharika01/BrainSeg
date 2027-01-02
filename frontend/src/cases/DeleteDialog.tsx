import { useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { leaveDeletedCase } from '../route.ts'
import { Dialog } from './Dialog.tsx'

interface Props {
  shown: Case
  onRefused: (reason: RequestFailure) => Promise<void>
  onClose: () => void
}

/** Ask once before erasing a case for good. */
export function DeleteDialog({ shown, onRefused, onClose }: Props) {
  const [deleting, setDeleting] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()
  const keep = useRef<HTMLButtonElement>(null)

  // The browser would focus the first button, and a second press of Enter would erase the case.
  useEffect(() => keep.current?.focus(), [])

  const explain = (reason: RequestFailure | undefined) => {
    if (reason?.code === 'case_not_found') {
      // Deleted in another tab, which is what this person wanted too.
      leaveDeletedCase()
    } else if (reason?.code === 'case_is_analyzing') {
      onClose()
      void onRefused(reason)
    } else {
      setFailure(reason)
      setDeleting(false)
    }
  }
  const erase = async () => {
    setDeleting(true)
    try {
      await send(`/api/cases/${shown.id}`, { method: 'DELETE' })
      leaveDeletedCase()
    } catch (error) {
      explain(error instanceof RequestFailure ? error : undefined)
    }
  }

  return (
    <Dialog title={`Delete ${shown.name}?`} onClose={onClose}>
      <p>This erases the case, its scans and its results. It can’t be undone.</p>
      <p className="refused" role="alert">
        {failure?.message}
      </p>
      <div className="dialog-buttons">
        <button
          type="button"
          className="button danger-button"
          disabled={deleting}
          onClick={() => void erase()}
        >
          {deleting ? 'Deleting…' : 'Delete case'}
        </button>
        <button ref={keep} type="button" className="button" onClick={onClose}>
          Keep it
        </button>
      </div>
    </Dialog>
  )
}

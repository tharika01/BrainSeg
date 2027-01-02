import { useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { Dialog } from './Dialog.tsx'

interface Props {
  shownCase: Pick<Case, 'id' | 'name'>
  /** The case is gone. The box stays until this is finished. */
  onDeleted: () => void | Promise<void>
  onRefused: (reason: RequestFailure) => Promise<void>
  onClose: () => void
}

/** Ask once before erasing a case for good. */
export function DeleteDialog({ shownCase, onDeleted, onRefused, onClose }: Props) {
  const [isDeleting, setIsDeleting] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()
  const keep = useRef<HTMLButtonElement>(null)

  // The browser would focus the first button, and a second press of Enter would erase the case.
  // Deleting turns both buttons off, so after a refusal the focus has to be put back too.
  useEffect(() => {
    if (!isDeleting) {
      keep.current?.focus()
    }
  }, [isDeleting])

  const explain = (reason: RequestFailure | undefined) => {
    if (reason?.code === 'case_not_found') {
      // Deleted in another tab, which is what this person wanted too.
      void onDeleted()
    } else if (reason?.code === 'case_is_analyzing') {
      onClose()
      void onRefused(reason)
    } else {
      setFailure(reason)
      setIsDeleting(false)
    }
  }
  const erase = async () => {
    setIsDeleting(true)
    setFailure(undefined)
    try {
      await send(`/api/cases/${shownCase.id}`, { method: 'DELETE' })
      await onDeleted()
    } catch (error) {
      explain(error instanceof RequestFailure ? error : undefined)
    }
  }

  return (
    <Dialog title={`Delete ${shownCase.name}?`} isBusy={isDeleting} onClose={onClose}>
      <p>This erases the case, its scans and its results. It can’t be undone.</p>
      <p className="refused" role="alert">
        {failure?.message}
      </p>
      <div className="dialog-buttons">
        <button
          type="button"
          className="button danger-button"
          disabled={isDeleting}
          onClick={() => void erase()}
        >
          {isDeleting ? 'Deleting…' : 'Delete case'}
        </button>
        <button ref={keep} type="button" className="button" disabled={isDeleting} onClick={onClose}>
          Keep it
        </button>
      </div>
    </Dialog>
  )
}

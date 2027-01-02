import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { leaveDeletedCase } from '../route.ts'
import { CancelDialog } from './CancelDialog.tsx'
import { STATUS_NAMES } from './caseProgress.ts'
import { DeleteDialog } from './DeleteDialog.tsx'
import { RenameDialog } from './RenameDialog.tsx'
import type { useCancel } from './useCancel.ts'

interface Props {
  shownCase: Case
  cancelling: ReturnType<typeof useCancel>
  /** The case after a rename or a cancel. */
  onChanged: (changed: Case) => void
  /** The case is gone, or turned out to be at another status. */
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** The case's status, and what can be done to the case as a whole. */
export function CaseActions({ shownCase, cancelling, onChanged, onRefused }: Props) {
  const [openDialog, setOpenDialog] = useState<'rename' | 'delete'>()
  const dialog = { shownCase, onRefused, onClose: () => setOpenDialog(undefined) }

  return (
    <>
      <span className={`status ${shownCase.status}`}>{STATUS_NAMES[shownCase.status]}</span>
      {/* Deleting has to wait until the analysis ends, and the list still offers Rename. */}
      <div className="case-buttons">
        {shownCase.status === 'analyzing' ? (
          <button type="button" className="button" onClick={cancelling.ask}>
            Cancel analysis
          </button>
        ) : (
          <>
            <button type="button" className="button" onClick={() => setOpenDialog('rename')}>
              Rename
            </button>
            <button type="button" className="button" onClick={() => setOpenDialog('delete')}>
              Delete
            </button>
          </>
        )}
      </div>
      {cancelling.isAsking && (
        <CancelDialog
          caseId={shownCase.id}
          onEnded={onChanged}
          onRefused={onRefused}
          onClose={cancelling.keepGoing}
        />
      )}
      {openDialog === 'rename' && <RenameDialog {...dialog} onRenamed={onChanged} />}
      {openDialog === 'delete' && (
        <DeleteDialog {...dialog} onDeleted={() => leaveDeletedCase(shownCase.id)} />
      )}
    </>
  )
}

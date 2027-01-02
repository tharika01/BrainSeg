import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { leaveDeletedCase } from '../route.ts'
import { STATUS_NAMES } from './caseProgress.ts'
import { DeleteDialog } from './DeleteDialog.tsx'
import { RenameDialog } from './RenameDialog.tsx'

interface Props {
  shownCase: Case
  onRenamed: (renamed: Case) => void
  /** The case is gone, or turned out to be at another status. */
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** The case's status, and what can be done to the case as a whole. */
export function CaseActions({ shownCase, onRenamed, onRefused }: Props) {
  const [openDialog, setOpenDialog] = useState<'rename' | 'delete'>()
  const isAnalyzing = shownCase.status === 'analyzing'
  const dialog = { shownCase, onRefused, onClose: () => setOpenDialog(undefined) }

  return (
    <>
      <span className="status">{STATUS_NAMES[shownCase.status]}</span>
      <div className="case-buttons">
        <button type="button" className="button" onClick={() => setOpenDialog('rename')}>
          Rename
        </button>
        <button
          type="button"
          className="button"
          disabled={isAnalyzing}
          aria-describedby={isAnalyzing ? 'why-no-delete' : undefined}
          onClick={() => setOpenDialog('delete')}
        >
          Delete
        </button>
      </div>
      {isAnalyzing && (
        <p id="why-no-delete" className="why-not">
          To delete this case, cancel the analysis first.
        </p>
      )}
      {openDialog === 'rename' && <RenameDialog {...dialog} onRenamed={onRenamed} />}
      {openDialog === 'delete' && (
        <DeleteDialog {...dialog} onDeleted={() => leaveDeletedCase(shownCase.id)} />
      )}
    </>
  )
}

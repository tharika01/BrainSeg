import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { BackToCases } from './BackToCases.tsx'
import { DeleteDialog } from './DeleteDialog.tsx'
import { RenameDialog } from './RenameDialog.tsx'
import { STATUS_NAMES } from './words.ts'

interface Props {
  shown: Case
  onRenamed: (renamed: Case) => void
  /** The case turned out to be at another status. */
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** The case's name and status, and what can be done to the case as a whole. */
export function CaseHeading({ shown, onRenamed, onRefused }: Props) {
  const [asking, setAsking] = useState<'rename' | 'delete'>()
  const close = () => setAsking(undefined)
  const isAnalyzing = shown.status === 'analyzing'

  return (
    <>
      <div className="title-row">
        <div className="case-title">
          <BackToCases />
          <h1>{shown.name}</h1>
        </div>
        <span className="status">{STATUS_NAMES[shown.status]}</span>
        <div className="case-buttons">
          <button type="button" className="button" onClick={() => setAsking('rename')}>
            Rename
          </button>
          <button
            type="button"
            className="button"
            disabled={isAnalyzing}
            onClick={() => setAsking('delete')}
          >
            Delete
          </button>
        </div>
      </div>
      {isAnalyzing && <p className="why-not">To delete this case, cancel the analysis first.</p>}
      {asking === 'rename' && <RenameDialog shown={shown} onRenamed={onRenamed} onClose={close} />}
      {asking === 'delete' && <DeleteDialog shown={shown} onRefused={onRefused} onClose={close} />}
    </>
  )
}

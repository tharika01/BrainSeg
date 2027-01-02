import { useState } from 'react'
import type { Case } from '../api/types.ts'
import { RenameDialog } from './RenameDialog.tsx'
import { STATUS_NAMES } from './words.ts'

interface Props {
  shown: Case
  onChange: (changed: Case) => void
}

/** The case's name and status, and what can be done to the case as a whole. */
export function CaseHeading({ shown, onChange }: Props) {
  const [renaming, setRenaming] = useState(false)

  return (
    <div className="title-row">
      <h1>{shown.name}</h1>
      <span className="status">{STATUS_NAMES[shown.status]}</span>
      <div className="case-buttons">
        <button type="button" className="button" onClick={() => setRenaming(true)}>
          Rename
        </button>
      </div>
      {renaming && (
        <RenameDialog shown={shown} onRenamed={onChange} onClose={() => setRenaming(false)} />
      )}
    </div>
  )
}

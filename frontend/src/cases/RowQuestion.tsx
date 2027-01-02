import type { RequestFailure } from '../api/send.ts'
import type { Case, CaseRow } from '../api/types.ts'
import type { Question } from './CaseRowButtons.tsx'
import { DeleteDialog } from './DeleteDialog.tsx'
import { RenameDialog } from './RenameDialog.tsx'

interface Props {
  question: Question
  row: CaseRow
  onRenamed: (renamed: Case) => void
  onDeleted: () => Promise<void>
  onRefused: (reason: RequestFailure) => Promise<void>
  onClose: () => void
}

/** The box a row's button opens: the same one the case's own page uses. */
export function RowQuestion({ question, row, onRenamed, onDeleted, ...shared }: Props) {
  return question === 'rename' ? (
    <RenameDialog shownCase={row} onRenamed={onRenamed} {...shared} />
  ) : (
    <DeleteDialog shownCase={row} onDeleted={onDeleted} {...shared} />
  )
}

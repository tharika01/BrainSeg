import type { CaseRow, CaseStatus, Result, Step } from '../api/types.ts'
import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from '../tumorTypes.ts'

export const STATUS_NAMES: Record<CaseStatus, string> = {
  draft: 'Draft',
  analyzing: 'Analyzing',
  done: 'Done',
  failed: 'Failed',
  cancelled: 'Cancelled',
}

/** The four steps in order, as the page names them. */
export const STEPS: { step: Step; name: string }[] = [
  { step: 'check_scans', name: 'Check scans' },
  { step: 'find_tumor', name: 'Find tumor' },
  { step: 'identify_type', name: 'Identify type' },
  { step: 'explain', name: 'Explain' },
]

export const RESULT_NAMES: Record<Result, string> = {
  glioblastoma: GLIOBLASTOMA,
  astrocytoma: ASTROCYTOMA,
  oligodendroglioma: OLIGODENDROGLIOMA,
  uncertain: 'Uncertain',
  no_tumor_detected: 'No tumor region detected',
}

function stepOf(row: CaseRow) {
  const index = STEPS.findIndex(({ step }) => step === row.current_step)
  const found = STEPS[index]
  return found && { number: index + 1, name: found.name }
}

const PROGRESS: Record<CaseStatus, (row: CaseRow) => string | null | undefined> = {
  draft: ({ scan_count: added }) => (added === 0 ? 'No scans yet' : `${added} of 4 scans added`),
  analyzing: (row) => {
    const step = stepOf(row)
    return step && `Step ${step.number} of 4: ${step.name}`
  },
  failed: (row) => {
    const step = stepOf(row)
    return step && `${step.name} didn’t finish`
  },
  cancelled: (row) => {
    const step = stepOf(row)
    return step && `Stopped at ${step.name}`
  },
  done: ({ result }) => result && RESULT_NAMES[result],
}

/** Where a case has got to, in a few words. Empty when the status already says it all. */
export const progressOf = (row: CaseRow): string => PROGRESS[row.status](row) ?? ''

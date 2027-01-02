import { useEffect, useRef, useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case, CaseRow, PageOfCases } from '../api/types.ts'
import type { Question } from './CaseRowButtons.tsx'

interface Cases {
  pageOfCases: PageOfCases | undefined
  reload: () => Promise<void>
  replace: (reply: PageOfCases) => void
}

/** Renaming and deleting from the list: which box is open, and how the list catches up. */
export function useRowChanges({ pageOfCases, reload, replace }: Cases) {
  const [asked, setAsked] = useState<{ question: Question; row: CaseRow }>()
  const [refusal, setRefusal] = useState<RequestFailure>()
  const [deletions, setDeletions] = useState(0)
  const heading = useRef<HTMLHeadingElement>(null)

  // The button that was pressed went with its row, so a keyboard starts again at the title.
  useEffect(() => {
    if (deletions > 0) {
      heading.current?.focus()
    }
  }, [deletions])

  const ask = (question: Question, row: CaseRow) => {
    setRefusal(undefined)
    setAsked({ question, row })
  }
  const onClose = () => setAsked(undefined)
  const onRenamed = ({ id, name }: Case) => {
    if (pageOfCases) {
      const cases = pageOfCases.cases.map((row) => (row.id === id ? { ...row, name } : row))
      replace({ ...pageOfCases, cases })
    }
  }
  const onDeleted = async () => {
    // The box stays until the row is gone, so a deleted case can't be clicked.
    await reload()
    onClose()
    setDeletions((count) => count + 1)
  }
  const onRefused = (reason: RequestFailure) => {
    setRefusal(reason)
    return reload()
  }
  return { asked, ask, refusal, heading, answers: { onRenamed, onDeleted, onRefused, onClose } }
}

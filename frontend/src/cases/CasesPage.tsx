import { useCallback, useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case, PageOfCases } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { addressOfPage, openCase, rememberListPage } from '../route.ts'
import { useTitle } from '../useTitle.ts'
import { CaseList } from './CaseList.tsx'
import './cases.css'
import { Problem } from './Problem.tsx'
import { useRowChanges } from './useRowChanges.ts'
import { RowQuestion } from './RowQuestion.tsx'

function useNewCase() {
  const [isCreating, setIsCreating] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()
  const leaving = useRef<AbortController>(undefined)

  // Someone who has gone elsewhere must not be pulled into the new case.
  useEffect(() => () => leaving.current?.abort(), [])

  const create = async () => {
    const asking = new AbortController()
    leaving.current = asking
    setIsCreating(true)
    setFailure(undefined)
    try {
      // Safe to repeat: the API returns the blank case if there already is one.
      const { signal } = asking
      const made = await send<Case>('/api/cases', { method: 'POST', signal })
      if (!signal.aborted) {
        openCase(made.id)
      }
    } catch (error) {
      setFailure(error instanceof RequestFailure ? error : undefined)
      setIsCreating(false)
    }
  }
  return { create, isCreating, failure }
}

function useCases(listPage: string) {
  const load = useCallback(
    (signal: AbortSignal) =>
      send<PageOfCases>(`/api/cases?page=${encodeURIComponent(listPage)}`, { signal }),
    [listPage],
  )
  const { reply, failure, reload, replace } = useReply(load)
  const isPastTheEnd = reply && reply.total_pages > 0 && reply.page > reply.total_pages

  useEffect(() => {
    if (isPastTheEnd) {
      // Replacing keeps Back working: it would only lead to the missing page again.
      window.location.replace(addressOfPage(reply.total_pages))
    } else if (reply) {
      rememberListPage(reply.page)
    }
  }, [isPastTheEnd, reply])
  return { pageOfCases: isPastTheEnd ? undefined : reply, failure, reload, replace }
}

interface NewCaseProps {
  isCreating: boolean
  onCreate: () => Promise<void>
}

function NewCaseButton({ isCreating, onCreate }: NewCaseProps) {
  return (
    <button
      type="button"
      className="button main-button"
      disabled={isCreating}
      onClick={() => void onCreate()}
    >
      {isCreating ? 'Creating…' : 'New case'}
    </button>
  )
}

/** Every case, newest first, and where a new one starts. */
export function CasesPage({ listPage }: { listPage: string }) {
  const { create, isCreating, failure: createFailure } = useNewCase()
  const cases = useCases(listPage)
  const { pageOfCases, failure, reload } = cases
  const { asked, ask, refusal, heading, answers } = useRowChanges(cases)
  useTitle('Cases · BrainSeg')

  return (
    <div className="wrap cases">
      <div className="title-row">
        <h1 ref={heading} tabIndex={-1}>
          Cases
        </h1>
        <NewCaseButton isCreating={isCreating} onCreate={create} />
      </div>
      {createFailure && <Problem failure={createFailure} onRetry={create} />}
      {failure && <Problem failure={failure} onRetry={reload} />}
      {refusal && (
        <p className="problem" role="alert">
          {refusal.message}
        </p>
      )}
      {!pageOfCases && !failure && <output>Loading your cases…</output>}
      {pageOfCases && <CaseList pageOfCases={pageOfCases} onAsk={ask} />}
      {asked && <RowQuestion {...asked} {...answers} />}
    </div>
  )
}

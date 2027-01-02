import { useCallback, useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case, PageOfCases } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { addressOfPage, openCase, rememberListPage } from '../route.ts'
import { useTitle } from '../useTitle.ts'
import { CaseList } from './CaseList.tsx'
import './cases.css'
import { Problem } from './Problem.tsx'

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
  const { reply, failure, reload } = useReply(load)
  const isPastTheEnd = reply && reply.total_pages > 0 && reply.page > reply.total_pages

  useEffect(() => {
    if (isPastTheEnd) {
      // Replacing keeps Back working: it would only lead to the missing page again.
      window.location.replace(addressOfPage(reply.total_pages))
    } else if (reply) {
      rememberListPage(reply.page)
    }
  }, [isPastTheEnd, reply])
  return { pageOfCases: isPastTheEnd ? undefined : reply, failure, reload }
}

/** Every case, newest first, and where a new one starts. */
export function CasesPage({ listPage }: { listPage: string }) {
  const { create, isCreating, failure: createFailure } = useNewCase()
  const { pageOfCases, failure, reload } = useCases(listPage)
  useTitle('Cases · BrainSeg')

  return (
    <div className="wrap cases">
      <div className="title-row">
        <h1>Cases</h1>
        <button
          type="button"
          className="button main-button"
          disabled={isCreating}
          onClick={() => void create()}
        >
          {isCreating ? 'Creating…' : 'New case'}
        </button>
      </div>
      {createFailure && <Problem failure={createFailure} onRetry={create} />}
      {failure && <Problem failure={failure} onRetry={reload} />}
      {!pageOfCases && !failure && <output>Loading your cases…</output>}
      {pageOfCases && <CaseList pageOfCases={pageOfCases} />}
    </div>
  )
}

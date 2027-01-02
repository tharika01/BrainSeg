import { useCallback, useEffect, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case, CaseList as Listed } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { addressOfPage, openCase, rememberListPage } from '../route.ts'
import { useTitle } from '../useTitle.ts'
import { CaseList } from './CaseList.tsx'
import './cases.css'
import { Problem } from './Problem.tsx'

function useNewCase() {
  const [creating, setCreating] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()

  const create = async () => {
    setCreating(true)
    setFailure(undefined)
    try {
      // Safe to repeat: the API returns the blank case if there already is one.
      const made = await send<Case>('/api/cases', { method: 'POST' })
      openCase(made.id)
    } catch (error) {
      setFailure(error instanceof RequestFailure ? error : undefined)
      setCreating(false)
    }
  }
  return { create: () => void create(), creating, failure }
}

function useCases(listPage: string) {
  const load = useCallback(
    (signal: AbortSignal) =>
      send<Listed>(`/api/cases?page=${encodeURIComponent(listPage)}`, { signal }),
    [listPage],
  )
  const cases = useReply(load)
  const { page = 1, total_pages: pages = 0 } = cases.reply ?? {}
  const isPastTheEnd = pages > 0 && page > pages

  useEffect(() => {
    if (isPastTheEnd) {
      // Replacing keeps Back working: it would only lead to the missing page again.
      window.location.replace(addressOfPage(pages))
    } else {
      rememberListPage(page)
    }
  }, [isPastTheEnd, page, pages])
  return { ...cases, reply: isPastTheEnd ? undefined : cases.reply }
}

/** Every case, newest first, and where a new one starts. */
export function CasesPage({ listPage }: { listPage: string }) {
  const { create, creating, failure } = useNewCase()
  const cases = useCases(listPage)
  useTitle('Cases · BrainSeg')

  return (
    <div className="wrap cases">
      <div className="title-row">
        <h1>Cases</h1>
        <button type="button" className="button main-button" disabled={creating} onClick={create}>
          {creating ? 'Creating…' : 'New case'}
        </button>
      </div>
      {failure && <Problem failure={failure} onRetry={create} />}
      {cases.failure && <Problem failure={cases.failure} onRetry={() => void cases.reload()} />}
      {!cases.reply && !cases.failure && <output>Loading your cases…</output>}
      {cases.reply && <CaseList listed={cases.reply} />}
    </div>
  )
}

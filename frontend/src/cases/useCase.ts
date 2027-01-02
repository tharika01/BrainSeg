import { useCallback, useState } from 'react'
import { type RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'

// What this page offered no longer applies, usually because the case changed in another tab.
const NO_LONGER_OFFERED = new Set([
  'not_a_draft',
  'case_is_analyzing',
  'case_not_blank',
  'sample_unavailable',
])

/** One case as the API last sent it, and anything wrong with the case as a whole. */
export function useCase(caseId: string) {
  const load = useCallback(
    (signal: AbortSignal) => send<Case>(`/api/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
  )
  const { reply, failure, reload, replace } = useReply(load)
  const [turnedAway, setTurnedAway] = useState<RequestFailure>()

  // Always ask for the case again, so replies out of order can't leave the page wrong.
  const endChange = (reason?: RequestFailure) => {
    // What asked for the change may be about to go, so the reason has to be said somewhere that stays.
    setTurnedAway(reason && NO_LONGER_OFFERED.has(reason.code) ? reason : undefined)
    return reload()
  }

  const isGone = failure?.code === 'case_not_found'
  return {
    shown: isGone ? undefined : reply,
    problem: failure ?? turnedAway,
    retry: failure && (() => void reload()),
    replace,
    endChange,
  }
}

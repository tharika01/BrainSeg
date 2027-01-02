import { useCallback, useState } from 'react'
import { type RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { isAboutTheCase } from './refusals.ts'

/** One case as the API last sent it, and anything wrong with the case as a whole. */
export function useCase(caseId: string) {
  const load = useCallback(
    (signal: AbortSignal) => send<Case>(`/api/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
  )
  const { reply, failure, reload, replace } = useReply(load)
  const [turnedAway, setTurnedAway] = useState<RequestFailure>()

  /** Always ask for the case again, so replies out of order can't leave the page wrong. */
  const reloadAfterChange = (reason?: RequestFailure) => {
    if (!reason) {
      setTurnedAway(undefined)
    } else if (isAboutTheCase(reason)) {
      setTurnedAway(reason)
    }
    return reload()
  }

  const isGone = failure?.code === 'case_not_found'
  return {
    shownCase: isGone ? undefined : reply,
    problem: failure ?? turnedAway,
    retry: failure && reload,
    replace,
    reloadAfterChange,
  }
}

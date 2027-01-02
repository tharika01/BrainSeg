import { useCallback, useState } from 'react'
import { type RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { isAboutTheCase } from './refusals.ts'
import { useWatch } from './useWatch.ts'

/** One case as the API last sent it, and anything wrong with the case as a whole. */
export function useCase(caseId: string) {
  const load = useCallback(
    (signal: AbortSignal) => send<Case>(`/api/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
  )
  const { reply, failure, reload, refresh, replace } = useReply(load)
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

  const showStarted = (started: Case) => {
    setTurnedAway(undefined)
    replace(started)
  }

  const isGone = failure?.code === 'case_not_found'
  const shownCase = isGone ? undefined : reply
  useWatch({ shownCase, failure, askAgain: refresh, askNow: reload })
  // While an analysis is watched the page asks again by itself, so nobody has to press anything.
  const isReconnecting = failure !== undefined && shownCase?.status === 'analyzing'
  return {
    shownCase,
    isReconnecting,
    problem: (isReconnecting ? undefined : failure) ?? turnedAway,
    retry: failure && reload,
    replace,
    showStarted,
    reloadAfterChange,
  }
}

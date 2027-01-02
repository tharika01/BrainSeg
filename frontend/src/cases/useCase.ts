import { useCallback, useEffect, useRef, useState } from 'react'
import { type RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { isAboutTheCase } from './refusals.ts'
import { useWatch } from './useWatch.ts'

/** One case as the API last sent it, and anything wrong with the case as a whole. */
export function useCase(caseId: string, analysisId: string | undefined) {
  const load = useCallback(
    (signal: AbortSignal) => send<Case>(`/api/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
  )
  const { reply, failure, reload, refresh, replace } = useReply(load)
  const [turnedAway, setTurnedAway] = useState<RequestFailure>()

  // Moving between the newest analysis and an earlier one is a good moment to catch up, because
  // there may be a newer one by now.
  const shownId = useRef(analysisId)
  useEffect(() => {
    if (shownId.current !== analysisId) {
      shownId.current = analysisId
      void refresh()
    }
  }, [analysisId, refresh])

  /** Always ask for the case again, so replies out of order can't leave the page wrong. */
  const reloadAfterChange = (reason?: RequestFailure) => {
    if (!reason) {
      setTurnedAway(undefined)
    } else if (isAboutTheCase(reason)) {
      setTurnedAway(reason)
    }
    return reload()
  }

  /** After Start or Change scans. What was said about the case before no longer applies. */
  const showMoved = (moved: Case) => {
    setTurnedAway(undefined)
    replace(moved)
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
    showMoved,
    reloadAfterChange,
  }
}

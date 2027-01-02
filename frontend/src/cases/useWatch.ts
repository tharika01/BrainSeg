import { useEffect } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'

// A step can take only a second, and someone watching should see each one begin and end.
const WHILE_RUNNING_MS = 500
const WHILE_WAITING_MS = 1000
const WHILE_FAILING_MS = 5000

interface Watched {
  shownCase: Case | undefined
  /** Why the latest question wasn't answered, if it wasn't. */
  failure: RequestFailure | undefined
  askAgain: () => Promise<void>
  /** Ask at once, even if an earlier question is still out. */
  askNow: () => Promise<void>
}

/** How long to wait before asking again, or undefined when there is nothing left to wait for. */
function pauseFor({ shownCase, failure }: Pick<Watched, 'shownCase' | 'failure'>) {
  if (shownCase?.status !== 'analyzing') {
    return undefined
  }
  if (failure) {
    return WHILE_FAILING_MS
  }
  const isRunning = shownCase.analysis?.steps.some(({ status }) => status === 'running')
  return isRunning ? WHILE_RUNNING_MS : WHILE_WAITING_MS
}

/** Keep asking about a case while it is being analyzed, and ask when someone returns to the page. */
export function useWatch({ shownCase, failure, askAgain, askNow }: Watched) {
  // Every answer is a new object, and every failure a new error. So this starts again after each
  // one, and the next question waits for the last answer.
  useEffect(() => {
    const pause = pauseFor({ shownCase, failure })
    if (pause === undefined) {
      return undefined
    }
    // A hidden tab lets the moment pass, and asks when someone returns to it.
    const askIfSeen = () => !document.hidden && void askAgain()
    const next = window.setTimeout(askIfSeen, pause)
    return () => window.clearTimeout(next)
  }, [shownCase, failure, askAgain])

  // A case that has ended may have been rerun in another tab, so it is asked about too.
  const mayHaveMoved = shownCase !== undefined && shownCase.status !== 'draft'
  useEffect(() => {
    if (!mayHaveMoved) {
      return undefined
    }
    const lookUp = () => {
      if (!document.hidden) {
        void askNow()
      }
    }
    document.addEventListener('visibilitychange', lookUp)
    return () => document.removeEventListener('visibilitychange', lookUp)
  }, [mayHaveMoved, askNow])
}

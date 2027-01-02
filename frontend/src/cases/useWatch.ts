import { useEffect } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'

const WHILE_RUNNING_MS = 2000
const WHILE_WAITING_MS = 5000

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
  const isRunning = shownCase.analysis?.steps.some(({ status }) => status === 'running')
  return isRunning && !failure ? WHILE_RUNNING_MS : WHILE_WAITING_MS
}

/** Keep asking about a case while it is being analyzed and someone can see the page. */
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

  const isWatching = shownCase?.status === 'analyzing'
  useEffect(() => {
    if (!isWatching) {
      return undefined
    }
    const lookUp = () => {
      if (!document.hidden) {
        void askNow()
      }
    }
    document.addEventListener('visibilitychange', lookUp)
    return () => document.removeEventListener('visibilitychange', lookUp)
  }, [isWatching, askNow])
}

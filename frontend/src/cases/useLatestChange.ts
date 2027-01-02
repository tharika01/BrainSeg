import { useCallback, useRef, useState } from 'react'
import { RequestFailure } from '../api/send.ts'
import type { Scan } from '../api/types.ts'
import { isAboutTheCase, mayHaveWorked } from './refusals.ts'

interface Refusal {
  reason: RequestFailure
  message: string
  /** The scan that was in the row at the time. */
  scanId: string | undefined
}

export interface Attempt {
  /** How much of the file has gone. At 100 it is being checked. Empty when nothing is uploading. */
  percent?: number
  isRemoving?: boolean
  refusal?: Refusal
  /** What just happened, for people who listen to the page rather than look at it. */
  outcome?: 'added' | 'removed' | 'upload stopped'
}

/** The reason to show in the row, unless it is said elsewhere or no longer true. */
function messageOf(refusal: Refusal | undefined, scan: Scan | undefined) {
  if (!refusal || isAboutTheCase(refusal.reason)) {
    return undefined
  }
  const hasChanged = refusal.scanId !== scan?.id
  // An empty row that has been filled since, perhaps by the sample patient, needs no reason.
  const isFilledSince = hasChanged && refusal.scanId === undefined
  const hasWorkedAfterAll = hasChanged && mayHaveWorked(refusal.reason)
  return isFilledSince || hasWorkedAfterAll ? undefined : refusal.message
}

/**
 * The newest change to one row. `onEnd` runs when a change is over, however it went, and the row
 * keeps showing the change until then, so it never flashes back while the page catches up.
 */
export function useLatestChange(
  scan: Scan | undefined,
  onEnd: (reason?: RequestFailure) => Promise<void>,
  startAs: () => Attempt,
) {
  const [attempt, setAttempt] = useState(startAs)
  // Changes are numbered, so an earlier one that ends late can't hide a newer one.
  const latest = useRef(0)

  /** Wait for a change to end, and show how it went. False if the row had moved on by then. */
  const follow = async (work: () => Promise<Attempt>, advice = '') => {
    latest.current += 1
    const thisChange = latest.current
    let result: Attempt = {}
    let reason: RequestFailure | undefined
    try {
      result = await work()
    } catch (error) {
      if (error instanceof RequestFailure) {
        reason = error
        result = { refusal: { reason, message: reason.message + advice, scanId: scan?.id } }
      }
    }
    await onEnd(reason)
    const isLatest = latest.current === thisChange
    if (isLatest) {
      setAttempt(result)
    }
    return isLatest
  }
  /** The row is going, so whatever is still running ends unseen. */
  const stopFollowing = useCallback(() => {
    latest.current += 1
  }, [])

  const { refusal, ...shown } = attempt
  return { ...shown, refusal: messageOf(refusal, scan), show: setAttempt, follow, stopFollowing }
}

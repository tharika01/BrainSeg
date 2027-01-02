import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'

interface Refusal {
  reason: RequestFailure
  /** Whether the case was asked for again since, so what shows is the case it was refused for. */
  hasCaughtUp: boolean
  stage?: string
}

const stageOf = (shownCase: Case | undefined) =>
  `${shownCase?.status} ${shownCase?.analysis?.id ?? ''}`

/** A refusal is dropped once the case moves on, because what it says is no longer true then. */
function keepWhileTrue(refusal: Refusal | undefined, stage: string) {
  if (!refusal?.hasCaughtUp || refusal.stage === stage) {
    return refusal
  }
  return refusal.stage === undefined ? { ...refusal, stage } : undefined
}

/** Why the last change to a case was refused, for as long as that is still true. */
export function useRefusal(shownCase: Case | undefined) {
  const [refusal, setRefusal] = useState<Refusal>()
  const stillTrue = keepWhileTrue(refusal, stageOf(shownCase))
  if (stillTrue !== refusal) {
    setRefusal(stillTrue)
  }
  return {
    refusal: stillTrue?.reason,
    refuse: (reason: RequestFailure) => setRefusal({ reason, hasCaughtUp: false }),
    /** The case on screen is now the one the refusal is about. */
    catchUp: () => setRefusal((last) => last && { ...last, hasCaughtUp: true }),
    forget: () => setRefusal(undefined),
  }
}

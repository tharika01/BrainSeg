import { useState } from 'react'
import type { Case } from '../api/types.ts'

/**
 * The question “Cancel this analysis?”. It is about one analysis, and it ends with that analysis,
 * however it ends: cancelled here or in another tab, or finished while the question was open.
 */
export function useCancel(shownCase: Case | undefined) {
  const [askedAbout, setAskedAbout] = useState<string>()
  const { status, analysis } = shownCase ?? {}
  const wasAsked = askedAbout !== undefined && askedAbout === analysis?.id
  return {
    isAsking: wasAsked && status === 'analyzing',
    /** The box and the button that opened it have gone. */
    hasEnded: wasAsked && status !== 'analyzing',
    hasFinishedFirst: wasAsked && status === 'done',
    ask: () => setAskedAbout(analysis?.id),
    keepGoing: () => setAskedAbout(undefined),
  }
}

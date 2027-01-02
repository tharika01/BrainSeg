import { useEffect, useState } from 'react'
import type { Analysis, Case, StepStatus } from '../api/types.ts'

/** Long enough to read a step's name, and short enough that nobody waits for it. */
const SHOW_EACH_MS = 700

const AFTER_EVERY_STEP = 5

/** How far an analysis is: 0 before it starts, then the number of the step it is at. */
function placeOf({ status, analysis }: Case): number {
  if (status === 'done') {
    return AFTER_EVERY_STEP
  }
  const steps = analysis?.steps ?? []
  const now = steps.findIndex((step) => step.status !== 'done')
  return now === 0 && steps[0]?.status === 'waiting' ? 0 : now + 1
}

/** The next place to show. A step that was skipped never ran, so it isn't shown running. */
function placeAfter(place: number, latest: Case) {
  const isSkipped = latest.analysis?.steps[place]?.status === 'skipped'
  return isSkipped ? AFTER_EVERY_STEP : place + 1
}

function statusAt(place: number, step: number): StepStatus {
  if (step === place) {
    return 'running'
  }
  return step < place ? 'done' : 'waiting'
}

/** The case as it was at an earlier step, with only what was known by then. */
function caseAt(place: number, latest: Case, analysis: Analysis): Case {
  const wasFound = place > 2
  return {
    ...latest,
    status: 'analyzing',
    can_rerun: false,
    can_change_scans: false,
    analysis: {
      ...analysis,
      steps: analysis.steps.map(({ step }, index) => ({
        step,
        status: statusAt(place, index + 1),
      })),
      outline_url: wasFound ? analysis.outline_url : null,
      volume_ml: wasFound ? analysis.volume_ml : null,
      model_answers: null,
      result: null,
      confidence: null,
      uncertain_because: null,
      size_limit_ml: null,
      explanation: null,
      finished_at: null,
    },
  }
}

/** Nobody is helped by a delay when something went wrong, or when the page isn't seen. */
const canWait = ({ status, analysis }: Case) =>
  (status === 'analyzing' || status === 'done') &&
  analysis?.service_responding === true &&
  !document.hidden

interface Shown {
  id: string | undefined
  place: number
}

/** What to show now, given what was shown last and whether that was on screen long enough. */
function choose(shown: Shown, wasSeen: boolean, latest: Case): Shown {
  const target = placeOf(latest)
  const isBehind = shown.id === latest.analysis?.id && shown.place < target
  if (isBehind && canWait(latest)) {
    return wasSeen ? { ...shown, place: placeAfter(shown.place, latest) } : shown
  }
  return { id: latest.analysis?.id, place: target }
}

/**
 * Show every step in order, each for a moment, even when several ended between two answers.
 * A case that had already moved on when the page opened is shown as it is.
 */
export function usePaced(latest: Case | undefined, isHurried: boolean): Case | undefined {
  const [shown, setShown] = useState<Shown>({ id: undefined, place: 0 })
  const [seen, setSeen] = useState<Shown>()
  useEffect(() => {
    const timer = window.setTimeout(() => setSeen(shown), SHOW_EACH_MS)
    return () => window.clearTimeout(timer)
  }, [shown])

  if (isHurried || !latest?.analysis) {
    return latest
  }
  const now = choose(shown, seen === shown, latest)
  if (now.id !== shown.id || now.place !== shown.place) {
    setShown(now)
  }
  return now.place < placeOf(latest) ? caseAt(now.place, latest, latest.analysis) : latest
}

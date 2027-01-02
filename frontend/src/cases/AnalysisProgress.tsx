import { useEffect, useRef } from 'react'
import type { Analysis, Step, StepStatus } from '../api/types.ts'
import { STEPS } from './caseProgress.ts'
import './analysis.css'

const STATUS_WORDS: Record<StepStatus, string> = {
  waiting: 'Waiting',
  running: 'Running',
  done: 'Done',
  failed: 'Failed',
  skipped: 'Skipped',
  cancelled: 'Cancelled',
}

interface Headline {
  heading: string
  text: string
}

const WAITING: Headline = {
  heading: 'Waiting to start',
  text: 'Your analysis is in line and will start by itself, so you can leave this page.',
}

const HEADLINES: Record<Step, (analysis: Analysis) => Headline> = {
  check_scans: () => ({
    heading: 'Checking your scans',
    text: 'We’re making sure all four scans are there and line up.',
  }),
  find_tumor: () => ({
    heading: 'Looking for a tumor',
    text: 'A model is studying every point of the four scans.',
  }),
  identify_type: ({ volume_ml: size }) => ({
    heading: 'We found an area that looks like a tumor',
    text: `${size === null ? '' : `It’s about ${Math.round(size)} ml in size. `}Now we’re working out its type.`,
  }),
  explain: () => ({
    heading: 'Almost done',
    text: 'Both models have answered. We’re putting the result into words.',
  }),
}

interface Props {
  analysis: Analysis
  /** Someone pressed Start just now, and that button has gone. */
  takesFocus: boolean
}

/** What is happening now, in words. It is read aloud when it changes. */
function WhatIsHappening({ analysis, takesFocus }: Props) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (takesFocus) {
      heading.current?.focus()
    }
  }, [takesFocus])

  const now = analysis.steps.find(({ status }) => status === 'running' || status === 'waiting')
  if (!now) {
    return null
  }
  const isInLine = now.step === 'check_scans' && now.status === 'waiting'
  const headline = isInLine ? WAITING : HEADLINES[now.step](analysis)
  return (
    <div className="analysis-now" aria-live="polite">
      <h2 ref={heading} tabIndex={-1}>
        {headline.heading}
      </h2>
      <p>{headline.text}</p>
      {!isInLine && <p className="quiet">You can leave this page. The analysis carries on.</p>}
      {analysis.is_made_up && <p className="quiet">Made-up values.</p>}
    </div>
  )
}

/** An analysis that hasn't ended: what is happening, and how far each step has got. */
export function AnalysisProgress({ analysis, takesFocus }: Props) {
  return (
    <section className="analysis">
      <WhatIsHappening analysis={analysis} takesFocus={takesFocus} />
      <ol className="steps" aria-label="Steps">
        {analysis.steps.map(({ step, status }) => (
          <li key={step} className={status}>
            <span className="step-name">{STEPS.find((known) => known.step === step)?.name}</span>{' '}
            <span className="step-status">{STATUS_WORDS[status]}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}

import { type ReactNode, useEffect, useRef } from 'react'
import type { Analysis, Case, Step } from '../api/types.ts'
import { AnalysisSteps } from './AnalysisSteps.tsx'
import './analysis.css'
import { RESULT_NAMES, STEPS } from './caseProgress.ts'
import { ResultText } from './ResultText.tsx'
import { aboutSizeOf } from './sizeOf.ts'

interface Headline {
  heading: string
  text: ReactNode
}

const WAITING: Headline = {
  heading: 'Waiting to start',
  text: <p>Your analysis is in line and will start by itself, so you can leave this page.</p>,
}

const CARRIES_ON = <p className="quiet">You can leave this page. The analysis carries on.</p>

const sizeSentence = (ml: number | null) =>
  ml === null ? '' : `It’s ${aboutSizeOf(ml)} in size, and its outline is shown on the scan. `

const RUNNING: Record<Step, (analysis: Analysis) => { heading: string; sentence: string }> = {
  check_scans: () => ({
    heading: 'Checking your scans',
    sentence: 'We’re making sure all four scans are there and line up.',
  }),
  find_tumor: () => ({
    heading: 'Looking for a tumor',
    sentence:
      'A model is studying every point of the four scans. If it finds a tumor, its outline will appear here.',
  }),
  identify_type: ({ volume_ml: size }) => ({
    heading: 'We found an area that looks like a tumor',
    sentence: `${sizeSentence(size)}Now we’re working out its type.`,
  }),
  explain: () => ({
    heading: 'Almost done',
    sentence: 'Both models have answered. We’re putting the result into words.',
  }),
}

function progress(analysis: Analysis): Headline | undefined {
  const now = analysis.steps.find(({ status }) => status === 'running' || status === 'waiting')
  if (!now) {
    return undefined
  }
  if (now.step === 'check_scans' && now.status === 'waiting') {
    return WAITING
  }
  const { heading, sentence } = RUNNING[now.step](analysis)
  return {
    heading,
    text: (
      <>
        <p>{sentence}</p>
        {CARRIES_ON}
      </>
    ),
  }
}

const result = (analysis: Analysis): Headline | undefined =>
  analysis.result
    ? { heading: RESULT_NAMES[analysis.result], text: <ResultText analysis={analysis} /> }
    : undefined

function failure(analysis: Analysis): Headline | undefined {
  const failed = analysis.steps.find(({ status }) => status === 'failed')
  const name = STEPS.find(({ step }) => step === failed?.step)?.name
  // A saved scan that can't be read stays that way, so this case can't get any further.
  const sentence =
    failed?.step === 'check_scans'
      ? 'We couldn’t use the scans saved in this case. Create a new case and add all four again.'
      : 'Something went wrong on our side. Your scans are saved.'
  return name ? { heading: `${name} didn’t finish`, text: <p>{sentence}</p> } : undefined
}

function cancelled(analysis: Analysis): Headline {
  const hasOutline = analysis.steps.some(
    ({ step, status }) => step === 'find_tumor' && status === 'done',
  )
  const sentence = hasOutline
    ? `The outline was finished. ${sizeSentence(analysis.volume_ml)}There is no tumor type.`
    : 'The outline wasn’t finished, so there is no result. Your scans are saved.'
  return { heading: 'You cancelled this analysis', text: <p>{sentence}</p> }
}

const HEADLINES: Partial<Record<Case['status'], (analysis: Analysis) => Headline | undefined>> = {
  analyzing: progress,
  done: result,
  failed: failure,
  cancelled,
}

interface Props {
  analysis: Analysis
  status: Case['status']
  /** What someone pressed last, when that button has gone. The heading then takes the focus. */
  focusAfter: 'start' | 'cancel' | undefined
}

/** What is happening now or what came out, in words. It is read aloud when it changes. */
function WhatIsHappening({ analysis, status, focusAfter }: Props) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (focusAfter) {
      heading.current?.focus()
    }
  }, [focusAfter])

  const headline = HEADLINES[status]?.(analysis)
  if (!headline) {
    return null
  }
  return (
    <div className="analysis-now" aria-live="polite">
      <h2 ref={heading} tabIndex={-1}>
        {headline.heading}
      </h2>
      {headline.text}
      {/* A result says this beside its release. */}
      {analysis.is_made_up && status !== 'done' && <p className="quiet">Made-up values.</p>}
    </div>
  )
}

/** An analysis, running or ended. One view for both, so a screen reader hears how it ends. */
export function AnalysisView(props: Props) {
  return (
    <section className="analysis">
      <WhatIsHappening {...props} />
      <AnalysisSteps analysis={props.analysis} isDone={props.status === 'done'} />
    </section>
  )
}

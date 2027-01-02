import { type ReactNode, useEffect, useRef } from 'react'
import type { Analysis, Case, Step } from '../api/types.ts'
import { AnalysisSteps } from './AnalysisSteps.tsx'
import './analysis.css'
import { STEPS } from './caseProgress.ts'
import { sizeOf } from './sizeOf.ts'

interface Headline {
  heading: string
  text: ReactNode
}

const WAITING: Headline = {
  heading: 'Waiting to start',
  text: <p>Your analysis is in line and will start by itself, so you can leave this page.</p>,
}

const CARRIES_ON = <p className="quiet">You can leave this page. The analysis carries on.</p>

function sizeSentence(ml: number | null) {
  if (ml === null) {
    return ''
  }
  return `It’s ${ml < 1 ? '' : 'about '}${sizeOf(ml)} in size. `
}

const RUNNING: Record<Step, (analysis: Analysis) => { heading: string; sentence: string }> = {
  check_scans: () => ({
    heading: 'Checking your scans',
    sentence: 'We’re making sure all four scans are there and line up.',
  }),
  find_tumor: () => ({
    heading: 'Looking for a tumor',
    sentence: 'A model is studying every point of the four scans.',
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

function result(analysis: Analysis): Headline | undefined {
  if (analysis.result !== 'no_tumor_detected') {
    return undefined
  }
  return {
    heading: 'No tumor region detected',
    text: (
      <>
        <p>
          <strong>This doesn’t mean the scan is healthy.</strong> A tumor can still be missed.
        </p>
        <p>{analysis.explanation}</p>
        <p>This isn’t a diagnosis. A doctor should always read the scan.</p>
        {!analysis.is_made_up && <p className="quiet">Result from release {analysis.release}.</p>}
      </>
    ),
  }
}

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

const HEADLINES: Partial<Record<Case['status'], (analysis: Analysis) => Headline | undefined>> = {
  analyzing: progress,
  done: result,
  failed: failure,
}

interface Props {
  analysis: Analysis
  status: Case['status']
  /** Someone pressed Start just now, and that button has gone. */
  takesFocus: boolean
}

/** What is happening now or what came out, in words. It is read aloud when it changes. */
function WhatIsHappening({ analysis, status, takesFocus }: Props) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (takesFocus) {
      heading.current?.focus()
    }
  }, [takesFocus])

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
      {analysis.is_made_up && <p className="quiet">Made-up values.</p>}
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

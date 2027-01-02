import type { ReactNode } from 'react'
import type { Analysis, Case, Step } from '../api/types.ts'
import { AnalysisSteps } from './AnalysisSteps.tsx'
import './analysis.css'
import { isMadeUp, RESULT_NAMES, STEPS } from './caseProgress.ts'
import { releaseName } from './releaseName.ts'
import { ResultText } from './ResultText.tsx'
import { aboutSizeOf } from './sizeOf.ts'
import { useFocusAfter } from './useFocusAfter.ts'

interface Headline {
  heading: string
  text: ReactNode
}

const WAITING: Headline = {
  heading: 'Waiting to start',
  text: <p>Your analysis is in line and will start by itself, so you can leave this page.</p>,
}

/** About the computer that runs our models, never the one this page is open on. */
const NOT_RESPONDING: Headline = {
  heading: 'The analysis service isn’t responding',
  text: <p>Your scans are saved. Your analysis will continue when the service is back.</p>,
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
  if (!analysis.service_responding) {
    return NOT_RESPONDING
  }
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

/** Which buttons the page has, so the words never point at one that isn't there. */
type Offers = Pick<Case, 'can_rerun' | 'can_change_scans'>

const NO_OFFERS: Offers = { can_rerun: false, can_change_scans: false }

/** What to do about a failure. Each button is named only when the page has it. */
function adviceAfter(failedStep: Step, offers: Offers) {
  // A saved scan that can't be read stays that way, so only adding the scans again can help.
  if (failedStep === 'check_scans') {
    return offers.can_change_scans
      ? 'Choose Change scans, then add all four again.'
      : 'Create a new case and add all four again.'
  }
  return offers.can_rerun && offers.can_change_scans
    ? 'Rerun the analysis. If it fails again, check that the scans are the right ones.'
    : undefined
}

const FAILED_AT: Partial<Record<Step, string>> = {
  check_scans: 'We couldn’t use the scans saved in this case.',
  // It reads the saved scans again, and they may be what went wrong. So nothing says they are safe.
  identify_type: 'Something went wrong on our side.',
}

function failure(analysis: Analysis, offers: Offers): Headline | undefined {
  const failed = analysis.steps.find(({ status }) => status === 'failed')
  if (!failed) {
    return undefined
  }
  const name = STEPS.find(({ step }) => step === failed.step)?.name
  const sentence =
    FAILED_AT[failed.step] ?? 'Something went wrong on our side. Your scans are saved.'
  const advice = adviceAfter(failed.step, offers)
  return {
    heading: `${name} didn’t finish`,
    text: (
      <>
        <p>{sentence}</p>
        {advice && <p>{advice}</p>}
      </>
    ),
  }
}

function cancelled(analysis: Analysis): Headline {
  const hasOutline = analysis.steps.some(
    ({ step, status }) => step === 'find_tumor' && status === 'done',
  )
  const sentence = hasOutline
    ? 'The outline was finished, so you can still see it. There is no tumor type.'
    : 'The outline wasn’t finished, so there is no result. Your scans are saved.'
  return { heading: 'You cancelled this analysis', text: <p>{sentence}</p> }
}

type Words = (analysis: Analysis, offers: Offers) => Headline | undefined

const HEADLINES: Partial<Record<Case['status'], Words>> = {
  analyzing: progress,
  done: result,
  failed: failure,
  cancelled,
}

interface Props {
  analysis: Analysis
  status: Case['status']
  /** What someone just did, when its button has gone. The heading then takes the focus. */
  focusAfter?: string | undefined
  offers?: Offers
  /** What can be done next, if anything. */
  whatNext?: ReactNode
}

/** What no real model gave, if anything. */
function sayMadeUp({ made_up: madeUp, result: found }: Analysis) {
  if (madeUp === 'everything') {
    return 'Made-up values.'
  }
  return isMadeUp(found, madeUp)
    ? 'The outline is from a real model. The tumor type is made up.'
    : undefined
}

/** Where the values come from. */
function Source({ analysis, status }: Pick<Props, 'analysis' | 'status'>) {
  const words = [
    sayMadeUp(analysis),
    status === 'done' && `Result from ${releaseName(analysis.release)}.`,
  ].filter(Boolean)
  return words.length > 0 && <p className="quiet">{words.join(' ')}</p>
}

/** What is happening now or what came out, in words. It is read aloud when it changes. */
function WhatIsHappening(props: Props) {
  const { analysis, status, focusAfter, offers = NO_OFFERS, whatNext } = props
  const heading = useFocusAfter<HTMLHeadingElement>(focusAfter)
  const headline = HEADLINES[status]?.(analysis, offers)
  if (!headline) {
    return null
  }
  return (
    <div className="analysis-now" aria-live="polite">
      <h2 ref={heading} tabIndex={-1}>
        {headline.heading}
      </h2>
      {headline.text}
      {whatNext}
      <Source analysis={analysis} status={status} />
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

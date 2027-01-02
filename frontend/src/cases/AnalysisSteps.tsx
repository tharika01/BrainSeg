import type { Analysis, Step, StepStatus } from '../api/types.ts'
import { STEPS } from './caseProgress.ts'
import { sizeOf } from './sizeOf.ts'

const STATUS_WORDS: Record<StepStatus, string> = {
  waiting: 'Waiting',
  running: 'Running',
  done: 'Done',
  failed: 'Failed',
  skipped: 'Skipped',
  cancelled: 'Cancelled',
}

/** What a finished step found, for the steps that find something. */
const FOUND: Partial<Record<Step, (analysis: Analysis) => string | null>> = {
  check_scans: () => 'All four line up',
  find_tumor: ({ volume_ml: size, result }) => {
    if (size !== null) {
      return `${sizeOf(size)} outlined`
    }
    return result === 'no_tumor_detected' ? 'Nothing outlined' : null
  },
}

function wordsFor(step: Step, status: StepStatus, analysis: Analysis) {
  if (status === 'done') {
    return FOUND[step]?.(analysis) ?? STATUS_WORDS.done
  }
  // "Skipped" would sound planned. After a failure, the later steps never got their turn.
  const hasFailed = analysis.steps.some((other) => other.status === 'failed')
  return status === 'skipped' && hasFailed ? 'Not run' : STATUS_WORDS[status]
}

interface Props {
  analysis: Analysis
  isDone: boolean
}

/** How far each step has got, or what it found. */
export function AnalysisSteps({ analysis, isDone }: Props) {
  // Once there is a result, its words are at the top of the page, so Explain has no row.
  const shown = analysis.steps.filter(({ step }) => !isDone || step !== 'explain')
  return (
    <>
      {isDone && <h3 className="steps-title">How we got here</h3>}
      <ol className="steps" aria-label="Steps">
        {shown.map(({ step, status }) => (
          <li key={step} className={status}>
            <span className="step-name">{STEPS.find((known) => known.step === step)?.name}</span>{' '}
            <span className="step-status">{wordsFor(step, status, analysis)}</span>
          </li>
        ))}
      </ol>
    </>
  )
}

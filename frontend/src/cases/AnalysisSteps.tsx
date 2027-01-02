import type { Analysis, Step, StepProgress, StepStatus, UncertainReason } from '../api/types.ts'
import { STEPS } from './caseProgress.ts'
import { sizeOf } from './sizeOf.ts'
import { StepDetails } from './StepDetails.tsx'

const STATUS_WORDS: Record<StepStatus, string> = {
  waiting: 'Waiting',
  running: 'Running',
  done: 'Done',
  failed: 'Failed',
  skipped: 'Skipped',
  cancelled: 'Cancelled',
}

const WHY_NO_TYPE: Record<UncertainReason, string> = {
  models_disagree: 'The models disagree',
  not_sure_enough: 'Not sure enough',
  too_small: 'Too small to name',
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
  identify_type: ({ result, uncertain_because: reason }) => {
    if (reason) {
      return WHY_NO_TYPE[reason]
    }
    // Both have answered, but what it adds up to isn't saved until the next step ends.
    return result ? 'Both models agree' : null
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

interface RowProps {
  progress: StepProgress
  analysis: Analysis
  canOpen: boolean
}

/** One step. Once there is a result, it opens in place to show what the step did. */
function StepRow({ progress: { step, status }, analysis, canOpen }: RowProps) {
  const words = (
    <>
      <span className="step-name">{STEPS.find((known) => known.step === step)?.name}</span>{' '}
      <span className="step-status">{wordsFor(step, status, analysis)}</span>
    </>
  )
  if (!canOpen) {
    return <li className={status}>{words}</li>
  }
  return (
    <li className={`${status} opens`}>
      <details>
        <summary>
          {words}
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m6 9 6 6 6-6" />
          </svg>
        </summary>
        <StepDetails step={step} analysis={analysis} />
      </details>
    </li>
  )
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
        {shown.map((progress) => (
          <StepRow
            key={progress.step}
            progress={progress}
            analysis={analysis}
            canOpen={isDone && progress.status === 'done'}
          />
        ))}
      </ol>
    </>
  )
}

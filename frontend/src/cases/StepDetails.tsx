import type { ReactNode } from 'react'
import type { Analysis, ModelAnswer, Step, UncertainReason } from '../api/types.ts'
import { ModelConfidences } from './ModelConfidences.tsx'
import { aboutSizeOf } from './sizeOf.ts'
import './stepDetails.css'
import { likeliestType, MODEL_NAMES } from './typeAnswers.ts'

const CHECKED = ['All four scans are here', 'Same grid of points', 'Scans line up']

function CheckScans() {
  return (
    <>
      <p>
        Before any model runs, we check that all four scans are there and sit in the same position.
      </p>
      <h4>What we checked</h4>
      <ul className="facts">
        {CHECKED.map((fact) => (
          <li key={fact}>
            {fact} <span>Yes</span>
          </li>
        ))}
      </ul>
    </>
  )
}

function FindTumor({ analysis }: { analysis: Analysis }) {
  if (analysis.result === 'no_tumor_detected') {
    return (
      <p>
        The model studied every point in the scan and didn’t mark any of them as tumor. It can still
        miss one.
      </p>
    )
  }
  return (
    <>
      <p>
        The model studies every point in the scan. The points it thinks belong to a tumor form one
        outline.
      </p>
      <p>The outline covers the whole tumor, including the swelling around it.</p>
    </>
  )
}

const WHY: Record<Exclude<UncertainReason, 'too_small'>, (answers: ModelAnswer[]) => string> = {
  models_disagree: (answers) => {
    const [first, second] = answers.map(
      (answer) => `${MODEL_NAMES[answer.model]} points to ${likeliestType(answer)}`,
    )
    return `${first} and ${second}, so the result is “Uncertain”.`
  },
  not_sure_enough: (answers) =>
    `Both point to ${answers.slice(0, 1).map(likeliestType).join('')}, but not strongly enough to name it, so the result is “Uncertain”.`,
}

function TooSmall({ size, limit }: { size: number; limit: number }) {
  return (
    <p>
      The outline is {aboutSizeOf(size)}. The smallest tumor our models learned from was{' '}
      {Math.round(limit * 10) / 10} ml, so their answers can’t be trusted here.
    </p>
  )
}

function IdentifyType({ analysis }: { analysis: Analysis }) {
  const { model_answers: answers, uncertain_because: reason } = analysis
  if (reason === 'too_small') {
    return <TooSmall size={analysis.volume_ml ?? 0} limit={analysis.size_limit_ml ?? 0} />
  }
  return (
    <>
      <p>
        {reason && answers
          ? WHY[reason](answers)
          : 'Two models study the outlined area in different ways. Radiomics measures its shape and texture. DenseNet-121 looks at the picture itself.'}
      </p>
      {answers && <ModelConfidences answers={answers} />}
    </>
  )
}

const DETAILS: Partial<Record<Step, (props: { analysis: Analysis }) => ReactNode>> = {
  check_scans: CheckScans,
  find_tumor: FindTumor,
  identify_type: IdentifyType,
}

function isMadeUp(step: Step, { made_up: madeUp }: Analysis) {
  // Nothing in Check scans comes from a model.
  return madeUp === 'everything'
    ? step !== 'check_scans'
    : madeUp === 'type' && step === 'identify_type'
}

/** What a finished step did and found. */
export function StepDetails({ step, analysis }: { step: Step; analysis: Analysis }) {
  const Details = DETAILS[step]
  return (
    <div className="step-details">
      {Details && <Details analysis={analysis} />}
      {isMadeUp(step, analysis) && <p className="quiet">Made-up values.</p>}
    </div>
  )
}

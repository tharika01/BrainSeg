import type { ModelAnswer } from '../api/types.ts'
import './modelConfidences.css'
import { percentOf } from './percentOf.ts'
import { MODEL_NAMES, TYPES } from './typeAnswers.ts'

function OneModel({ answer }: { answer: ModelAnswer }) {
  const name = MODEL_NAMES[answer.model]
  return (
    <>
      <h5>{name}</h5>
      <ul className="confidences" aria-label={`How sure ${name} is`}>
        {TYPES.map(({ type, name: typeName }) => (
          <li key={type}>
            <span>{typeName}</span> <span>{percentOf(answer[type])}</span>
            {/* The number beside it says the same. */}
            <span className="confidence-bar" aria-hidden="true">
              <span style={{ width: `${answer[type] * 100}%` }} />
            </span>
          </li>
        ))}
      </ul>
    </>
  )
}

/** How sure each model is of each type. */
export function ModelConfidences({ answers }: { answers: ModelAnswer[] }) {
  return (
    <>
      <h4>How sure each model is</h4>
      {answers.map((answer) => (
        <OneModel key={answer.model} answer={answer} />
      ))}
    </>
  )
}

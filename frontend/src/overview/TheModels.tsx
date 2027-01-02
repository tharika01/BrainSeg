import {
  MODEL_NAMES,
  type ModelName,
  NEW_HOSPITAL,
  type Score,
  SCORE_GROUPS,
} from './modelScores.ts'

const MODELS: { name: ModelName; text: string }[] = [
  {
    name: 'Measurements',
    text: 'Measures the tumor’s size, shape, brightness and texture, then weighs those numbers with logistic regression, a simple and well-understood method.',
  },
  {
    name: 'DenseNet-121',
    text: 'Learns patterns from the image itself. Each layer reuses what the earlier layers in its block found.',
  },
  {
    name: 'ResNet-18',
    text: 'Also learns from the image. Shortcuts between its layers make a deep network easier to train.',
  },
]

const inWords = ({ percent, low, high }: Score) => `${percent}% (${low} to ${high})`
const { patients, learnedFromBoth, learnedFromOther } = NEW_HOSPITAL

const FINDINGS = [
  {
    title: 'Two models stay',
    text: 'Measurements and DenseNet-121 score about the same, and ResNet-18 falls behind. BrainSeg will compare the answers of the first two.',
  },
  {
    title: 'The rarest type is the hardest',
    text: 'Even the best model finds only half of the oligodendrogliomas. Most of the ones it misses are named astrocytoma.',
  },
  {
    title: 'A new hospital can be harder',
    text: `On ${patients} UTSW patients, DenseNet-121 averages ${inWords(learnedFromBoth)} when it has learned from both hospitals, and ${inWords(learnedFromOther)} when it has learned only from UCSF. The other models, and the same check the other way round, showed no clear change.`,
  },
]

interface ScoreProps extends Score {
  model: ModelName
}

function ScoreBar({ model, percent, low, high }: ScoreProps) {
  return (
    <div className="score">
      <div>
        <span>{model}</span>
        <span>
          {percent}%{' '}
          <span className="range">
            ({low} to {high})
          </span>
        </span>
      </div>
      <div className="track" aria-hidden="true">
        <div style={{ width: `${percent}%` }} />
      </div>
    </div>
  )
}

function Points({ points }: { points: { title: string; text: string }[] }) {
  return (
    <div className="trio">
      {points.map(({ title, text }) => (
        <div key={title}>
          <h3>{title}</h3>
          <p>{text}</p>
        </div>
      ))}
    </div>
  )
}

export function TheModels() {
  return (
    <section className="wrap band" id="models" aria-labelledby="models-title">
      <h2 id="models-title">Three models competed to name the type</h2>
      <p className="lead">
        All three learned from the same patients and the same tumor outlines, so the comparison is
        fair.
      </p>
      <Points points={MODELS.map(({ name, text }) => ({ title: name, text }))} />
      <h3 className="scores-title">How often each model gets a type right</h3>
      <p className="note">
        Every patient was scored by a model that hadn’t learned from them. Brackets show the range
        the true score is likely to fall in. These are not the final test, which is still locked
        away.
      </p>
      <div className="results">
        {SCORE_GROUPS.map(({ title, about, scores }) => (
          <div key={title}>
            <h4>{title}</h4>
            <p className="note">{about}</p>
            {MODEL_NAMES.map((model) => (
              <ScoreBar key={model} model={model} {...scores[model]} />
            ))}
          </div>
        ))}
      </div>
      <h3 className="scores-title">What we learned</h3>
      <Points points={FINDINGS} />
    </section>
  )
}

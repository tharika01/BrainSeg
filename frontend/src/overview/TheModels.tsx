import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from './tumorTypes.ts'

const MODELS = [
  {
    name: 'Radiomics baseline',
    text: 'Measures the tumor’s size, shape, brightness and texture, then decides from those numbers.',
  },
  {
    name: 'ResNet',
    text: 'Learns patterns from the image itself. Shortcuts between its layers make a deep network easier to train.',
  },
  {
    name: 'DenseNet',
    text: 'Also learns from the image, but each layer reuses what all the earlier layers in its block found.',
  },
]

// Invented, and labelled so on screen. Replace with measured scores once models are trained.
const MADE_UP_SCORES = [
  { type: GLIOBLASTOMA, scores: { Radiomics: 88, ResNet: 90, DenseNet: 91 } },
  { type: ASTROCYTOMA, scores: { Radiomics: 64, ResNet: 69, DenseNet: 71 } },
  { type: OLIGODENDROGLIOMA, scores: { Radiomics: 51, ResNet: 55, DenseNet: 58 } },
]

function Score({ model, percent }: { model: string; percent: number }) {
  return (
    <div className="score">
      <div>
        <span>{model}</span>
        <span>{percent}%</span>
      </div>
      <div className="track" aria-hidden="true">
        <div style={{ width: `${percent}%` }} />
      </div>
    </div>
  )
}

export function TheModels() {
  return (
    <section className="wrap band" id="models" aria-labelledby="models-title">
      <h2 id="models-title">Three models will compete to name the type</h2>
      <p className="lead">
        All three will study the same outlined tumor, so the comparison is fair. The simple one sets
        the score the other two must beat.
      </p>
      <div className="trio">
        {MODELS.map(({ name, text }) => (
          <div key={name}>
            <h3>{name}</h3>
            <p>{text}</p>
          </div>
        ))}
      </div>
      <h3 className="scores-title">How often each model gets a type right</h3>
      <p className="made-up">Made-up numbers to show the layout. Nothing has been trained yet.</p>
      <div className="trio">
        {MADE_UP_SCORES.map(({ type, scores }) => (
          <div key={type}>
            <h4>{type}</h4>
            {Object.entries(scores).map(([model, percent]) => (
              <Score key={model} model={model} percent={percent} />
            ))}
          </div>
        ))}
      </div>
    </section>
  )
}

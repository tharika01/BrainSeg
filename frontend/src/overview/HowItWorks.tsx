import type { ReactNode } from 'react'
import { type SampleScan, tumorVolumeMl } from '../scan/sampleScan.ts'
import { SliceCanvas } from '../scan/SliceCanvas.tsx'
import type { ScanState } from '../scan/useSampleScan.ts'
import { GLIOBLASTOMA } from '../tumorTypes.ts'

const SCANS = [
  { modality: 't1', name: 'T1' },
  { modality: 't1c', name: 'T1 contrast' },
  { modality: 't2', name: 'T2' },
  { modality: 'flair', name: 'FLAIR' },
] as const

function FourScans({ scan }: { scan: SampleScan }) {
  return (
    <div className="four-scans">
      {SCANS.map(({ modality, name }) => (
        <figure key={modality}>
          <figcaption>{name}</figcaption>
          <SliceCanvas scan={scan} modality={modality} label={`${name} scan, seen from above`} />
        </figure>
      ))}
    </div>
  )
}

function SampleResult({ scan }: { scan: SampleScan }) {
  return (
    <div className="sample-result">
      <span>Sample result</span>
      <strong>{GLIOBLASTOMA}</strong>
      <span>About {tumorVolumeMl(scan).toFixed(0)} ml. Both models agree.</span>
      <span>Made up to show the idea. Not a model’s answer.</span>
    </div>
  )
}

interface Step {
  picture: (scan: SampleScan) => ReactNode
  title: string
  text: string
  by: string
}

const STEPS: Step[] = [
  {
    picture: (scan) => <FourScans scan={scan} />,
    title: 'Read four scans',
    text: 'Four MRI types of the same brain are lined up, because each shows something the others miss.',
    by: 'Checked before anything runs',
  },
  {
    picture: (scan) => (
      <SliceCanvas
        scan={scan}
        modality="t1c"
        outlined
        label="The scan with the dataset’s tumor outline in color"
      />
    ),
    title: 'Outline the tumor',
    text: 'A model marks the whole tumor, swelling included. The outline in this picture is the dataset’s, not the model’s.',
    by: 'MONAI’s ready-trained outline model',
  },
  {
    picture: (scan) => (
      <SliceCanvas
        scan={scan}
        modality="t1c"
        closeUp
        label="Close-up of the area around the tumor"
      />
    ),
    title: 'Identify the type',
    text: 'Only the area around the tumor is passed on, and each model gives a probability for three types.',
    by: 'Measurements and DenseNet-121, trained by us',
  },
  {
    picture: (scan) => <SampleResult scan={scan} />,
    title: 'Explain the result',
    text: 'The size, type and confidence become a few plain sentences. If the models disagree, it says so.',
    by: 'Fixed wording, nothing invented',
  },
]

export function HowItWorks({ scan }: { scan: ScanState }) {
  return (
    <section className="wrap band" id="how" aria-labelledby="how-title">
      <h2 id="how-title">How a scan becomes an answer</h2>
      <p className="lead">
        Four steps, shown here on the same patient. The models are trained, but this website can’t
        run them or explain their answers yet.
      </p>
      <ol className="process">
        {STEPS.map(({ picture, title, text, by }) => (
          <li key={title}>
            <div className="film">
              {typeof scan === 'string' ? (
                <span className="no-picture">{scan === 'loading' ? 'Loading' : 'No picture'}</span>
              ) : (
                picture(scan)
              )}
            </div>
            <h3>{title}</h3>
            <p>{text}</p>
            <p className="by">{by}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

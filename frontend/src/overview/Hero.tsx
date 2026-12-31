import { useMemo, useState } from 'react'
import type { ScanState } from '../scan/useSampleScan.ts'
import './hero.css'
import { HeroBrain } from './HeroBrain.tsx'
import { heroStages } from './stages.ts'

const FIND_THE_TUMOR = 1

export function Hero({ scan }: { scan: ScanState }) {
  const [selected, setSelected] = useState(FIND_THE_TUMOR)
  // Set while the visitor has moved the slice slider away from the step's own cut.
  const [ownCut, setOwnCut] = useState<number>()
  const [no3D, setNo3D] = useState(false)

  const loaded = typeof scan === 'string' ? undefined : scan
  const stages = useMemo(() => heroStages(loaded), [loaded])
  const stageView = stages[selected]?.view
  const view = useMemo(
    () => stageView && { ...stageView, cut: ownCut ?? stageView.cut },
    [stageView, ownCut],
  )

  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="wrap">
        <div>
          <h1 id="hero-title">From an MRI scan to an answer you can follow</h1>
          <p>
            {loaded && !no3D && 'Drag the brain to turn it. '}
            Pick a step to see what BrainSeg will do with a patient’s scan.
          </p>
          <ul className="stages">
            {stages.map((stage, i) => (
              <li key={stage.name}>
                <button
                  type="button"
                  aria-pressed={i === selected}
                  onClick={() => {
                    setSelected(i)
                    setOwnCut(undefined)
                  }}
                >
                  {stage.name}
                  {i === selected && <span>{stage.text}</span>}
                </button>
              </li>
            ))}
          </ul>
          <a className="button" href="#cases">
            Go to Cases
          </a>
        </div>
        {view && (
          <HeroBrain
            scan={no3D ? 'no-3d' : scan}
            view={view}
            onCut={setOwnCut}
            onNo3D={() => setNo3D(true)}
          />
        )}
      </div>
    </section>
  )
}

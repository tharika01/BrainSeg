import { BrainCanvas } from '../brain3d/BrainCanvas.tsx'
import type { BrainView } from '../brain3d/view.ts'
import { SampleCredit } from '../scan/SampleCredit.tsx'
import type { ScanState } from '../scan/useSampleScan.ts'

interface HeroBrainProps {
  scan: ScanState | 'no-3d'
  view: BrainView
  onCut: (cut: number) => void
  onNo3D: () => void
}

const MESSAGE = {
  loading: 'Loading the 3D brain',
  unavailable: 'The sample scan couldn’t be loaded, so there is no 3D brain to show.',
  'no-3d': 'This browser can’t show the 3D brain. The pictures below show the same scan.',
}

function ScanSourceNote() {
  return (
    <p className="film-note">
      Real scan and outline from <SampleCredit />, cropped, with brightness adjusted. The outline
      isn’t the work of a BrainSeg model.
    </p>
  )
}

export function HeroBrain({ scan, view, onCut, onNo3D }: HeroBrainProps) {
  if (typeof scan === 'string') {
    return (
      <div>
        <output className="no-brain">{MESSAGE[scan]}</output>
        {scan === 'no-3d' && <ScanSourceNote />}
      </div>
    )
  }
  const percent = view.cut * 100

  return (
    <div>
      <BrainCanvas scan={scan} view={view} onUnavailable={onNo3D} />
      <label className="cut">
        Slice through
        <input
          type="range"
          min={25}
          max={100}
          step="any"
          value={percent}
          aria-valuetext={`${percent.toFixed(0)}% of the brain shown`}
          onChange={(event) => onCut(event.target.valueAsNumber / 100)}
        />
      </label>
      <ScanSourceNote />
    </div>
  )
}

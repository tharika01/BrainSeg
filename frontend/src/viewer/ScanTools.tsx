import type { ScanType } from '../api/types.ts'
import { nameOf, SCAN_ORDER } from './scanOrder.ts'

interface ScanButtonsProps {
  chosen: ScanType
  onChoose: (type: ScanType) => void
}

export function ScanButtons({ chosen, onChoose }: ScanButtonsProps) {
  return (
    <fieldset className="choose-scan">
      <legend className="only-heard">Which scan to show</legend>
      {SCAN_ORDER.map((type) => (
        <button
          key={type}
          type="button"
          aria-pressed={type === chosen}
          onClick={() => onChoose(type)}
        >
          {nameOf(type)}
        </button>
      ))}
    </fieldset>
  )
}

export interface OutlineLook {
  isOn: boolean
  /** From 0 to 100. */
  percent: number
}

interface OutlineToolsProps {
  look: OutlineLook
  onChange: (look: OutlineLook) => void
}

/** Show, hide and fade the outline. */
export function OutlineTools({ look, onChange }: OutlineToolsProps) {
  return (
    <div className="outline-tools">
      <label>
        <input
          type="checkbox"
          checked={look.isOn}
          onChange={(event) => onChange({ ...look, isOn: event.target.checked })}
        />
        Outline
      </label>
      <input
        type="range"
        aria-label="Outline strength"
        aria-valuetext={`${look.percent}%`}
        min={0}
        max={100}
        value={look.percent}
        disabled={!look.isOn}
        onChange={(event) => onChange({ ...look, percent: event.target.valueAsNumber })}
      />
    </div>
  )
}

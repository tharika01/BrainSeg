import type { RequestFailure } from '../api/send.ts'
import type { Scan } from '../api/types.ts'
import type { ScanKind } from './scanTypes.ts'
import { SlotButtons } from './SlotButtons.tsx'
import { useSlot } from './useSlot.ts'

interface StatusProps {
  name: string
  scan: Scan | undefined
  percent: number | undefined
  refusal: string | undefined
}

function Picture({ name, scan, percent, refusal }: StatusProps) {
  const refused = refusal ? 'refused' : ''
  if (percent !== undefined) {
    return (
      <div className="scan-picture" aria-hidden="true">
        {percent}%
      </div>
    )
  }
  if (!scan) {
    return <div className={`scan-picture empty ${refused}`} />
  }
  return (
    <div className={`scan-picture ${refused}`}>
      <img
        key={scan.id}
        src={scan.preview_url}
        alt={`Middle of the ${name} scan`}
        // A missing picture doesn't matter to the analysis, so the row just goes without it.
        onError={({ currentTarget }) => currentTarget.remove()}
      />
    </div>
  )
}

function ScanStatus({ name, scan, percent, refusal }: StatusProps) {
  if (percent !== undefined) {
    return (
      <div className="scan-status">
        <p>{percent < 100 ? `Uploading, ${percent}%` : 'Checking your scan'}</p>
        <progress value={percent} max={100} aria-label={`${name} upload`} />
      </div>
    )
  }
  return (
    <div className="scan-status">
      {scan && <p>{scan.file_name}</p>}
      {refusal && (
        <p className="refused" role="alert">
          {refusal}
        </p>
      )}
      {!scan && !refusal && <p className="not-added">Not added yet</p>}
    </div>
  )
}

interface Props {
  kind: ScanKind
  path: string
  scan: Scan | undefined
  /** Runs when a change to the row is over, with the reason if it failed. */
  onChangeEnd: (failure?: RequestFailure) => Promise<void>
}

/** One of a case's four scans: what is in it now, and what can be done. */
export function ScanRow({ kind: { name, about }, path, scan, onChangeEnd }: Props) {
  const slot = useSlot(path, scan, onChangeEnd)
  const { percent, isRemoving, refusal, outcome } = slot
  const status = { name, scan, percent, refusal }

  return (
    <li className="scan-row">
      <Picture {...status} />
      <div className="scan-name">
        <h2>{name}</h2>
        <p>{about}</p>
      </div>
      <ScanStatus {...status} />
      <output className="only-heard">
        {percent === 100 ? `Checking ${name}` : outcome && `${name} ${outcome}`}
      </output>
      <SlotButtons
        name={name}
        isFilled={scan !== undefined}
        isUploading={percent !== undefined}
        isRemoving={isRemoving}
        onChoose={slot.choose}
        onStop={slot.stop}
        onRemove={slot.remove}
      />
    </li>
  )
}

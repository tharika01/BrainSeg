import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { ScanRow } from './ScanRow.tsx'
import { namesOf, SCAN_TYPES } from './scanTypes.ts'

interface Props {
  shown: Case
  onUploadEnd: (failure?: RequestFailure) => Promise<void>
}

function whyOff({ missing_scans: missing }: Case) {
  return missing.length > 0 ? `Still needed: ${namesOf(missing)}` : 'Analysis isn’t available yet'
}

/** A case whose scans can still change. */
export function DraftCase({ shown, onUploadEnd }: Props) {
  return (
    <>
      <p className="lead">
        Add four scans of the same patient from the same visit, as .nii or .nii.gz files. They must
        already be prepared: skull removed, lined up with each other, 240 × 240 × 155 points at 1
        mm.
      </p>
      <ul className="scan-rows" aria-label="Scans">
        {SCAN_TYPES.map((kind) => (
          <ScanRow
            key={kind.type}
            kind={kind}
            path={`/api/cases/${shown.id}/scans/${kind.type}`}
            scan={shown.scans.find((scan) => scan.scan_type === kind.type)}
            onUploadEnd={onUploadEnd}
          />
        ))}
      </ul>
      <div className="start-row">
        <button type="button" className="button main-button" disabled aria-describedby="why-off">
          Start analysis
        </button>
        <p id="why-off">{whyOff(shown)}</p>
      </div>
    </>
  )
}

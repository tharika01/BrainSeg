import type { RequestFailure } from '../api/send.ts'
import type { Case, ScanProblem } from '../api/types.ts'
import { SampleOffer } from './SampleOffer.tsx'
import { ScanRow } from './ScanRow.tsx'
import { namesOf, SCAN_TYPES } from './scanTypes.ts'

interface Props {
  shown: Case
  onChangeEnd: (failure?: RequestFailure) => Promise<void>
  onSampleAdded: () => Promise<void>
}

const WHY_NOT_TOGETHER: Record<ScanProblem['code'], string> = {
  same_scan_twice: 'Each row needs a different scan.',
  scans_do_not_line_up: 'The scans need to line up first.',
}

function whyOff({ missing_scans: missing, scan_problems: [problem] }: Case) {
  if (problem) {
    return WHY_NOT_TOGETHER[problem.code]
  }
  return missing.length > 0 ? `Still needed: ${namesOf(missing)}` : 'Analysis isn’t available yet'
}

/** A case whose scans can still change. */
export function DraftCase({ shown, onChangeEnd, onSampleAdded }: Props) {
  const isSampleReady =
    shown.missing_scans.length === 0 && shown.scans.every(({ is_sample: isSample }) => isSample)

  return (
    <>
      {!isSampleReady && (
        <p className="lead">
          Add four scans of the same patient from the same visit, as .nii or .nii.gz files. They
          must already be prepared: skull removed, lined up with each other, 240 × 240 × 155 points
          at 1 mm.
        </p>
      )}
      {shown.scan_problems.map(({ code, message }) => (
        <p key={`${code} ${message}`} className="problem" role="alert">
          {message}
        </p>
      ))}
      <ul className="scan-rows" aria-label="Scans">
        {SCAN_TYPES.map((kind) => (
          <ScanRow
            key={kind.type}
            kind={kind}
            path={`/api/cases/${shown.id}/scans/${kind.type}`}
            scan={shown.scans.find((scan) => scan.scan_type === kind.type)}
            onChangeEnd={onChangeEnd}
          />
        ))}
      </ul>
      <div className="start-row">
        <button type="button" className="button main-button" disabled aria-describedby="why-off">
          Start analysis
        </button>
        <p id="why-off">{whyOff(shown)}</p>
      </div>
      {shown.can_add_sample && (
        <SampleOffer
          path={`/api/cases/${shown.id}/sample-scans`}
          onAdded={onSampleAdded}
          onRefused={onChangeEnd}
        />
      )}
    </>
  )
}

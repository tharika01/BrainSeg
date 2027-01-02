import type { RequestFailure } from '../api/send.ts'
import type { Case, ScanProblem } from '../api/types.ts'
import { SampleOffer } from './SampleOffer.tsx'
import { ScanRow } from './ScanRow.tsx'
import { namesOf, SCAN_TYPES } from './scanTypes.ts'
import './scanRows.css'

interface Props {
  shownCase: Case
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
export function DraftCase({ shownCase, onChangeEnd, onSampleAdded }: Props) {
  const holdsWholeSample =
    shownCase.missing_scans.length === 0 &&
    shownCase.scans.every(({ is_sample: isSample }) => isSample)

  return (
    <>
      {!holdsWholeSample && (
        <p className="lead">
          Add four scans of the same patient from the same visit, as .nii or .nii.gz files. They
          must already be prepared: skull removed, lined up with each other, 240 × 240 × 155 points
          at 1 mm.
        </p>
      )}
      {shownCase.scan_problems.map(({ code, message }) => (
        <p key={`${code} ${message}`} className="problem" role="alert">
          {message}
        </p>
      ))}
      <ul className="scan-rows" aria-label="Scans">
        {SCAN_TYPES.map((kind) => (
          <ScanRow
            key={kind.type}
            kind={kind}
            path={`/api/cases/${shownCase.id}/scans/${kind.type}`}
            scan={shownCase.scans.find((scan) => scan.scan_type === kind.type)}
            onChangeEnd={onChangeEnd}
          />
        ))}
      </ul>
      <div className="start-row">
        <button type="button" className="button main-button" disabled aria-describedby="why-off">
          Start analysis
        </button>
        <p id="why-off">{whyOff(shownCase)}</p>
      </div>
      {shownCase.can_add_sample && (
        <SampleOffer
          path={`/api/cases/${shownCase.id}/sample-scans`}
          onAdded={onSampleAdded}
          onRefused={onChangeEnd}
        />
      )}
    </>
  )
}

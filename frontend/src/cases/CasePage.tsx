import { useCallback } from 'react'
import { send } from '../api/send.ts'
import type { Case, CaseStatus } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { useTitle } from '../useTitle.ts'
import './cases.css'
import { Problem } from './Problem.tsx'
import { namesOf, SCAN_TYPES } from './scanTypes.ts'

const STATUS_NAMES: Record<CaseStatus, string> = {
  draft: 'Draft',
  analyzing: 'Analyzing',
  done: 'Done',
  failed: 'Failed',
  cancelled: 'Cancelled',
}

function ScanRows() {
  return (
    <ul className="scan-rows" aria-label="Scans">
      {SCAN_TYPES.map(({ type, name, about }) => (
        <li key={type} className="scan-row">
          <div className="scan-picture empty" />
          <div className="scan-name">
            <h2>{name}</h2>
            <p>{about}</p>
          </div>
          <p className="scan-state">Not added yet</p>
        </li>
      ))}
    </ul>
  )
}

function DraftCase({ shown }: { shown: Case }) {
  return (
    <>
      <p className="lead">
        Add four scans of the same patient from the same visit, as .nii or .nii.gz files. They must
        already be prepared: skull removed, lined up with each other, 240 × 240 × 155 points at 1
        mm.
      </p>
      <ScanRows />
      <div className="start-row">
        <button type="button" className="button main-button" disabled aria-describedby="why-off">
          Start analysis
        </button>
        <p id="why-off">Still needed: {namesOf(shown.missing_scans)}</p>
      </div>
    </>
  )
}

/** One case. What it shows depends on the case's status. */
export function CasePage({ caseId }: { caseId: string }) {
  const load = useCallback(
    (signal: AbortSignal) => send<Case>(`/api/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
  )
  const { reply: shown, failure, reload } = useReply(load)
  useTitle(`${shown?.name ?? 'Case'} · BrainSeg`)

  return (
    <div className="wrap cases">
      <a className="back" href="#cases">
        All cases
      </a>
      {failure && <Problem failure={failure} onRetry={() => void reload()} />}
      {!shown && !failure && <output>Opening the case…</output>}
      {shown && (
        <>
          <div className="title-row">
            <h1>{shown.name}</h1>
            <span className="status">{STATUS_NAMES[shown.status]}</span>
          </div>
          {shown.status === 'draft' && <DraftCase shown={shown} />}
        </>
      )}
    </div>
  )
}

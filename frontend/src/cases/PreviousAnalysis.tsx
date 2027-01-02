import { useCallback } from 'react'
import { send } from '../api/send.ts'
import type { Analysis, Case, Scan } from '../api/types.ts'
import { useReply } from '../api/useReply.ts'
import { addressOfCase } from '../route.ts'
import { ScanViewer } from '../viewer/ScanViewer.tsx'
import { AnalysisView } from './AnalysisView.tsx'
import { Problem } from './Problem.tsx'
import { isHopeless } from './refusals.ts'
import { releaseName } from './releaseName.ts'
import './rerun.css'
import { useFocusAfter } from './useFocusAfter.ts'

const SHOW_NEWEST = 'Show newest'

/** How an earlier analysis ended. The case's own status is about the newest one. */
function endOf({ result, steps }: Analysis): Case['status'] {
  if (result) {
    return 'done'
  }
  return steps.some(({ status }) => status === 'failed') ? 'failed' : 'cancelled'
}

interface NoteProps {
  /** Unknown until the analysis arrives, if the case doesn't list it. */
  release: number | undefined
  newestAddress: string
  focusAfter: string | undefined
}

/** Says that this isn't the newest analysis, and leads back to it. */
function PreviousNote({ release, newestAddress, focusAfter }: NoteProps) {
  const link = useFocusAfter<HTMLAnchorElement>(focusAfter)
  return (
    <div className="side-note previous-note">
      <p>
        <strong>
          Previous analysis{release === undefined ? '' : `, from ${releaseName(release)}`}.
        </strong>
      </p>
      <a ref={link} className="button" href={newestAddress}>
        {SHOW_NEWEST}
      </a>
    </div>
  )
}

function Contents({ analysis, scans }: { analysis: Analysis | undefined; scans: Scan[] }) {
  if (!analysis) {
    return <output>Opening the analysis…</output>
  }
  return (
    <div className="beside-scan">
      <AnalysisView analysis={analysis} status={endOf(analysis)} />
      <ScanViewer scans={scans} outlineUrl={analysis.outline_url} />
    </div>
  )
}

interface Props {
  caseId: string
  analysisId: string
  scans: Scan[]
  listedRelease: number | undefined
  /** The newest analysis was just cancelled from here, so its button has gone. */
  focusAfter: string | undefined
}

/** An analysis from before the newest one. Everything here is its own, and it no longer changes. */
export function PreviousAnalysis({ caseId, analysisId, scans, listedRelease, focusAfter }: Props) {
  const load = useCallback(
    (signal: AbortSignal) =>
      send<Analysis>(`/api/cases/${caseId}/analyses/${encodeURIComponent(analysisId)}`, { signal }),
    [caseId, analysisId],
  )
  const { reply: analysis, failure, reload } = useReply(load)
  const newestAddress = addressOfCase(caseId)

  if (failure && isHopeless(failure)) {
    return <Problem failure={failure} wayOut={{ address: newestAddress, words: SHOW_NEWEST }} />
  }
  return (
    <>
      <PreviousNote
        release={analysis?.release ?? listedRelease}
        newestAddress={newestAddress}
        focusAfter={focusAfter}
      />
      {failure && <Problem failure={failure} onRetry={reload} />}
      {!failure && <Contents analysis={analysis} scans={scans} />}
    </>
  )
}

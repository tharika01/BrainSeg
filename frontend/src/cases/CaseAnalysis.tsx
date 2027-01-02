import type { RequestFailure } from '../api/send.ts'
import type { Analysis, Case } from '../api/types.ts'
import { addressOfAnalysis } from '../route.ts'
import { ScanViewer } from '../viewer/ScanViewer.tsx'
import { AnalysisView } from './AnalysisView.tsx'
import { PreviousAnalysis } from './PreviousAnalysis.tsx'
import { useFreshEvent } from './useFocusAfter.ts'
import { WhatNext } from './WhatNext.tsx'
import './rerun.css'

interface Props {
  shownCase: Case
  newest: Analysis
  /** The analysis in the address, if there is one. */
  openedId: string | undefined
  focusAfter: string | undefined
  onStarted: (started: Case) => void
  onScansCanChange: (draft: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** The newest analysis of a case, or an earlier one that someone opened. */
export function CaseAnalysis({ shownCase, newest, openedId, ...rest }: Props) {
  const { focusAfter, ...actions } = rest
  const justHappened = useFreshEvent(focusAfter, openedId)
  const earlier = shownCase.previous_analyses
  const previousId = openedId === newest.id ? undefined : openedId
  const place = earlier.findIndex(({ id }) => id === previousId)
  // From the newest it leads to the latest earlier result, and from there to the one before it.
  const next = previousId && place === -1 ? undefined : earlier[place + 1]

  return (
    <>
      {previousId ? (
        <PreviousAnalysis
          key={previousId}
          caseId={shownCase.id}
          analysisId={previousId}
          scans={shownCase.scans}
          listedRelease={earlier[place]?.release}
          focusAfter={justHappened}
        />
      ) : (
        <div className="beside-scan">
          <AnalysisView
            analysis={newest}
            status={shownCase.status}
            offers={shownCase}
            focusAfter={justHappened}
            whatNext={<WhatNext key={newest.id} shownCase={shownCase} {...actions} />}
          />
          <ScanViewer scans={shownCase.scans} outlineUrl={newest.outline_url} />
        </div>
      )}
      {next && (
        <p className="earlier-result">
          <a href={addressOfAnalysis(shownCase.id, next.id)}>View previous analysis</a>
        </p>
      )}
    </>
  )
}

import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useTitle } from '../useTitle.ts'
import { ScanViewer } from '../viewer/ScanViewer.tsx'
import { AnalysisView } from './AnalysisView.tsx'
import { BackToCases } from './BackToCases.tsx'
import { CaseActions } from './CaseActions.tsx'
import './cases.css'
import { DraftCase } from './DraftCase.tsx'
import { Problem } from './Problem.tsx'
import { SampleNotice } from './SampleNotice.tsx'
import { useCancel } from './useCancel.ts'
import { useCase } from './useCase.ts'

interface ContentsProps {
  shownCase: Case
  /** Someone asked to cancel, and the analysis has ended since. */
  hasJustEnded: boolean
  onChangeEnd: (reason?: RequestFailure) => Promise<void>
  onStarted: (started: Case) => void
}

/** What a case holds, which depends on its status. */
function CaseContents({ shownCase, hasJustEnded, onChangeEnd, onStarted }: ContentsProps) {
  const [hasJustAddedSample, setHasJustAddedSample] = useState(false)
  const [hasJustStarted, setHasJustStarted] = useState(false)
  const showStarted = (started: Case) => {
    setHasJustStarted(true)
    onStarted(started)
  }
  const justPressed = hasJustStarted ? 'start' : undefined
  const onSampleAdded = () => {
    setHasJustAddedSample(true)
    return onChangeEnd()
  }

  return (
    <>
      {shownCase.scans.some((scan) => scan.is_sample) && (
        <SampleNotice takesFocus={hasJustAddedSample} />
      )}
      {shownCase.status === 'draft' && (
        <DraftCase
          shownCase={shownCase}
          onChangeEnd={onChangeEnd}
          onSampleAdded={onSampleAdded}
          onStarted={showStarted}
        />
      )}
      {shownCase.status !== 'draft' && shownCase.analysis && (
        <div className="beside-scan">
          <AnalysisView
            analysis={shownCase.analysis}
            status={shownCase.status}
            focusAfter={hasJustEnded ? 'cancel' : justPressed}
          />
          <ScanViewer
            key={shownCase.id}
            scans={shownCase.scans}
            outlineUrl={shownCase.analysis.outline_url}
          />
        </div>
      )}
    </>
  )
}

/** Always the same arrow, so it keeps the keyboard focus when the case arrives. */
function CaseTitle({ name, isOpening }: { name: string | undefined; isOpening: boolean }) {
  return (
    <div className="case-title">
      <BackToCases />
      {name && <h1>{name}</h1>}
      {isOpening && <output>Opening the case…</output>}
    </div>
  )
}

interface NotesProps {
  isReconnecting: boolean
  hasFinishedFirst: boolean
}

/** Always on the page, because screen readers only read out changes inside something they know. */
function Notes({ isReconnecting, hasFinishedFirst }: NotesProps) {
  return (
    <output>
      {hasFinishedFirst && (
        <span className="finished-first">The analysis finished before it could be cancelled.</span>
      )}
      {isReconnecting && (
        <span className="interrupted">
          We can’t reach BrainSeg right now. This is your last progress, and we’re reconnecting.
        </span>
      )}
    </output>
  )
}

/** One case, with its name, its status and the way back to the others. */
export function CasePage({ caseId }: { caseId: string }) {
  const { shownCase, isReconnecting, problem, retry, replace, showStarted, reloadAfterChange } =
    useCase(caseId)
  const cancelling = useCancel(shownCase)
  useTitle(`${shownCase?.name ?? 'Case'} · BrainSeg`)

  return (
    <div className="wrap cases">
      <div className="title-row">
        <CaseTitle name={shownCase?.name} isOpening={!shownCase && !problem} />
        {shownCase && (
          <CaseActions
            shownCase={shownCase}
            cancelling={cancelling}
            onChanged={replace}
            onRefused={reloadAfterChange}
          />
        )}
      </div>
      {problem && <Problem failure={problem} onRetry={retry} />}
      <Notes isReconnecting={isReconnecting} hasFinishedFirst={cancelling.hasFinishedFirst} />
      {shownCase && (
        <CaseContents
          shownCase={shownCase}
          hasJustEnded={cancelling.hasEnded}
          onChangeEnd={reloadAfterChange}
          onStarted={showStarted}
        />
      )}
    </div>
  )
}

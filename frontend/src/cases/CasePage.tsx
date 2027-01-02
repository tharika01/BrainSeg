import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useTitle } from '../useTitle.ts'
import { BackToCases } from './BackToCases.tsx'
import { CaseAnalysis } from './CaseAnalysis.tsx'
import { CaseActions } from './CaseActions.tsx'
import './cases.css'
import { DraftCase } from './DraftCase.tsx'
import { Problem } from './Problem.tsx'
import { SampleNotice } from './SampleNotice.tsx'
import { useCancel } from './useCancel.ts'
import { useCase } from './useCase.ts'

interface ContentsProps {
  shownCase: Case
  /** The analysis in the address, if there is one. */
  analysisId: string | undefined
  /** Someone asked to cancel, and the analysis has ended since. */
  hasJustEnded: boolean
  onChangeEnd: (reason?: RequestFailure) => Promise<void>
  onStarted: (started: Case) => void
}

/** What a case holds, which depends on its status. */
function CaseContents({ shownCase, hasJustEnded, onChangeEnd, ...rest }: ContentsProps) {
  const [hasJustAddedSample, setHasJustAddedSample] = useState(false)
  const [startedId, setStartedId] = useState<string>()
  const showStarted = (started: Case) => {
    setStartedId(started.analysis?.id)
    rest.onStarted(started)
  }
  // It names the analysis, so starting a second one on the same page counts as something new.
  const justStarted = startedId && `started ${startedId}`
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
        <CaseAnalysis
          shownCase={shownCase}
          newest={shownCase.analysis}
          openedId={rest.analysisId}
          focusAfter={hasJustEnded ? `ended ${shownCase.analysis.id}` : justStarted}
          onStarted={showStarted}
          onRefused={onChangeEnd}
        />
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

interface Props {
  caseId: string
  /** An analysis to show instead of the newest. The name, status and buttons stay the case's. */
  analysisId?: string | undefined
}

/** One case, with its name, its status and the way back to the others. */
export function CasePage({ caseId, analysisId }: Props) {
  const { shownCase, isReconnecting, problem, retry, replace, showStarted, reloadAfterChange } =
    useCase(caseId, analysisId)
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
          analysisId={analysisId}
          hasJustEnded={cancelling.hasEnded}
          onChangeEnd={reloadAfterChange}
          onStarted={showStarted}
        />
      )}
    </div>
  )
}

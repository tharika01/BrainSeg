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
import { isAboutTheCase } from './refusals.ts'
import { SampleNotice } from './SampleNotice.tsx'
import { useCancel } from './useCancel.ts'
import { useCase } from './useCase.ts'
import { usePaced } from './usePaced.ts'

interface ContentsProps {
  shownCase: Case
  /** The analysis in the address, if there is one. */
  analysisId: string | undefined
  /** Someone asked to cancel, and the analysis has ended since. */
  hasJustEnded: boolean
  onChangeEnd: (reason?: RequestFailure) => Promise<void>
  onMoved: (moved: Case) => void
}

/** What a case holds, which depends on its status. */
function CaseContents({ shownCase, hasJustEnded, onChangeEnd, ...rest }: ContentsProps) {
  const [hasJustAddedSample, setHasJustAddedSample] = useState(false)
  const [hasChosenToChange, setHasChosenToChange] = useState(false)
  // Each names what it is about, so doing the same thing again counts as something new.
  const [justHappened, setJustHappened] = useState<string>()
  const showStarted = (started: Case) => {
    setHasChosenToChange(false)
    setJustHappened(`started ${started.analysis?.id}`)
    rest.onMoved(started)
  }
  const showDraft = (draft: Case) => {
    setHasChosenToChange(true)
    rest.onMoved(draft)
  }
  const onRefused = async (reason: RequestFailure) => {
    await onChangeEnd(reason)
    // The case was something else by then, so the button that was pressed has gone.
    if (isAboutTheCase(reason)) {
      setJustHappened(`${reason.code} ${shownCase.analysis?.id}`)
    }
  }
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
          hasChosenToChange={hasChosenToChange}
        />
      )}
      {shownCase.status !== 'draft' && shownCase.analysis && (
        <CaseAnalysis
          shownCase={shownCase}
          newest={shownCase.analysis}
          openedId={rest.analysisId}
          focusAfter={hasJustEnded ? `ended ${shownCase.analysis.id}` : justHappened}
          onStarted={showStarted}
          onScansCanChange={showDraft}
          onRefused={onRefused}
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
  const {
    shownCase: latest,
    isReconnecting,
    problem,
    retry,
    replace,
    showMoved,
    reloadAfterChange,
  } = useCase(caseId, analysisId)
  const cancelling = useCancel(latest)
  // Someone who pressed Cancel is told at once how it ended.
  const shownCase = usePaced(latest, cancelling.hasEnded)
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
          onMoved={showMoved}
        />
      )}
    </div>
  )
}

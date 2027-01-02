import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useTitle } from '../useTitle.ts'
import { BackToCases } from './BackToCases.tsx'
import { CaseActions } from './CaseActions.tsx'
import './cases.css'
import { DraftCase } from './DraftCase.tsx'
import { Problem } from './Problem.tsx'
import { SampleNotice } from './SampleNotice.tsx'
import { useCase } from './useCase.ts'

interface ContentsProps {
  shownCase: Case
  onChangeEnd: (reason?: RequestFailure) => Promise<void>
}

/** What a case holds, which depends on its status. */
function CaseContents({ shownCase, onChangeEnd }: ContentsProps) {
  const [hasJustAddedSample, setHasJustAddedSample] = useState(false)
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
        <DraftCase shownCase={shownCase} onChangeEnd={onChangeEnd} onSampleAdded={onSampleAdded} />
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

/** One case, with its name, its status and the way back to the others. */
export function CasePage({ caseId }: { caseId: string }) {
  const { shownCase, problem, retry, replace, reloadAfterChange } = useCase(caseId)
  useTitle(`${shownCase?.name ?? 'Case'} · BrainSeg`)

  return (
    <div className="wrap cases">
      <div className="title-row">
        <CaseTitle name={shownCase?.name} isOpening={!shownCase && !problem} />
        {shownCase && (
          <CaseActions shownCase={shownCase} onRenamed={replace} onRefused={reloadAfterChange} />
        )}
      </div>
      {problem && <Problem failure={problem} onRetry={retry} />}
      {shownCase && <CaseContents shownCase={shownCase} onChangeEnd={reloadAfterChange} />}
    </div>
  )
}

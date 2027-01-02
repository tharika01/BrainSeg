import { useState } from 'react'
import type { Case } from '../api/types.ts'
import { useTitle } from '../useTitle.ts'
import { BackToCases } from './BackToCases.tsx'
import { CaseHeading } from './CaseHeading.tsx'
import './cases.css'
import { DraftCase } from './DraftCase.tsx'
import { Problem } from './Problem.tsx'
import { SampleNotice } from './SampleNotice.tsx'
import { useCase } from './useCase.ts'

const titleOf = (shown?: Case) => `${shown?.name ?? 'Case'} · BrainSeg`

/** One case. What it shows depends on the case's status. */
export function CasePage({ caseId }: { caseId: string }) {
  const { shown, problem, retry, replace, endChange } = useCase(caseId)
  const [hasJustAddedSample, setHasJustAddedSample] = useState(false)
  useTitle(titleOf(shown))

  const onSampleAdded = () => {
    setHasJustAddedSample(true)
    return endChange()
  }

  return (
    <div className="wrap cases">
      {!shown && <BackToCases />}
      {problem && <Problem failure={problem} onRetry={retry} />}
      {!shown && !problem && <output>Opening the case…</output>}
      {shown && (
        <>
          <CaseHeading shown={shown} onRenamed={replace} onRefused={endChange} />
          {shown.scans.some((scan) => scan.is_sample) && (
            <SampleNotice takesFocus={hasJustAddedSample} />
          )}
          {shown.status === 'draft' && (
            <DraftCase shown={shown} onChangeEnd={endChange} onSampleAdded={onSampleAdded} />
          )}
        </>
      )}
    </div>
  )
}

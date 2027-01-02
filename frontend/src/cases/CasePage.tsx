import { useTitle } from '../useTitle.ts'
import { CaseHeading } from './CaseHeading.tsx'
import './cases.css'
import { DraftCase } from './DraftCase.tsx'
import { Problem } from './Problem.tsx'
import { useCase } from './useCase.ts'

/** One case. What it shows depends on the case's status. */
export function CasePage({ caseId }: { caseId: string }) {
  const { shown, problem, retry, replace, endChange } = useCase(caseId)
  useTitle(`${shown?.name ?? 'Case'} · BrainSeg`)

  return (
    <div className="wrap cases">
      <a className="back" href="#cases">
        All cases
      </a>
      {problem && <Problem failure={problem} onRetry={retry} />}
      {!shown && !problem && <output>Opening the case…</output>}
      {shown && (
        <>
          <CaseHeading shown={shown} onRenamed={replace} onRefused={endChange} />
          {shown.status === 'draft' && <DraftCase shown={shown} onChangeEnd={endChange} />}
        </>
      )}
    </div>
  )
}

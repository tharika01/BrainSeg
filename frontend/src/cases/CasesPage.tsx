import { useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { openCase } from '../route.ts'
import { useTitle } from '../useTitle.ts'
import './cases.css'
import { Problem } from './Problem.tsx'

function useNewCase() {
  const [creating, setCreating] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()

  const create = async () => {
    setCreating(true)
    setFailure(undefined)
    try {
      // Safe to repeat: the API returns the blank case if there already is one.
      const made = await send<Case>('/api/cases', { method: 'POST' })
      openCase(made.id)
    } catch (error) {
      setFailure(error instanceof RequestFailure ? error : undefined)
      setCreating(false)
    }
  }
  return { create: () => void create(), creating, failure }
}

/** Where every case starts. */
export function CasesPage() {
  const { create, creating, failure } = useNewCase()
  useTitle('Cases · BrainSeg')

  return (
    <div className="wrap cases">
      <div className="title-row">
        <h1>Cases</h1>
        <button type="button" className="button main-button" disabled={creating} onClick={create}>
          {creating ? 'Creating…' : 'New case'}
        </button>
      </div>
      {failure && <Problem failure={failure} onRetry={create} />}
      <p className="lead">Start one, then add four MRI scans from the same visit.</p>
    </div>
  )
}

import { useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { isAboutTheCase, mayHaveWorked } from './refusals.ts'

interface Props {
  caseId: string
  onStarted: (started: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** Starting the analysis. Pressing twice is harmless: the second press gets the same one back. */
export function useStart({ caseId, onStarted, onRefused }: Props) {
  const [isStarting, setIsStarting] = useState(false)
  const [refusal, setRefusal] = useState<string>()

  const start = async () => {
    setIsStarting(true)
    setRefusal(undefined)
    try {
      onStarted(await send<Case>(`/api/cases/${caseId}/analyze`, { method: 'POST' }))
    } catch (error) {
      if (error instanceof RequestFailure) {
        // With BrainSeg out of reach, asking for the case would only fail a second time.
        if (!mayHaveWorked(error)) {
          await onRefused(error)
        }
        // The page already says what is about the whole case.
        setRefusal(isAboutTheCase(error) ? undefined : error.message)
      }
    }
    setIsStarting(false)
  }

  return { start, isStarting, refusal }
}

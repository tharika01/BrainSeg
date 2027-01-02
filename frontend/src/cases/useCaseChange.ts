import { useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { isAboutTheCase, mayHaveWorked } from './refusals.ts'

interface Props {
  path: string
  onChanged: (changed: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** A button that moves the whole case on, such as Start. The reply is the case as it is now. */
export function useCaseChange({ path, onChanged, onRefused }: Props) {
  const [isChanging, setIsChanging] = useState(false)
  const [refusal, setRefusal] = useState<string>()

  const change = async () => {
    setIsChanging(true)
    setRefusal(undefined)
    try {
      onChanged(await send<Case>(path, { method: 'POST' }))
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
    setIsChanging(false)
  }

  return { change, isChanging, refusal }
}

import type { RequestFailure } from '../api/send.ts'
import type { Case } from '../api/types.ts'
import { useCaseChange } from './useCaseChange.ts'

interface Props {
  caseId: string
  onStarted: (started: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** Starting the analysis. Pressing twice is harmless: the second press gets the same one back. */
export function useStart({ caseId, onStarted, onRefused }: Props) {
  const path = `/api/cases/${caseId}/analyze`
  const { change, isChanging, refusal } = useCaseChange({ path, onChanged: onStarted, onRefused })
  return { start: change, isStarting: isChanging, refusal }
}

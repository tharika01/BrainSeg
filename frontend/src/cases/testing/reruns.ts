import type { Analysis, Case } from '../../api/types.ts'
import { analysisWith, READY_CASE } from './fakeApi.ts'

/** An analysis that outlined nothing, with these words of its own. */
const nothingFound = (id: string, release: number, explanation: string): Analysis => ({
  ...analysisWith('done', 'done', 'skipped', 'done'),
  id,
  release,
  finished_at: '2027-01-02T09:40:00Z',
  result: 'no_tumor_detected',
  explanation,
})

export const FIRST = nothingFound('first', 1, 'The first explanation.')
export const SECOND = nothingFound('second', 2, 'The second explanation.')

const listed = ({ id, release }: Analysis) => ({
  id,
  release,
  finished_at: '2027-01-02T09:40:00Z',
  result: 'no_tumor_detected' as const,
})

const caseOf = (status: Case['status'], analysis: Analysis, more: Partial<Case> = {}): Case => ({
  ...READY_CASE,
  status,
  analysis,
  ...more,
})

const WAITING = analysisWith('waiting', 'waiting', 'waiting', 'waiting')

/** One result, and nothing newer to run it with. */
export const ONE_RESULT = caseOf('done', FIRST)
/** The same, once other models are in use. */
export const NEWER_MODELS = caseOf('done', FIRST, { can_rerun: true })
export const FAILED = caseOf('failed', analysisWith('done', 'failed', 'skipped', 'skipped'), {
  can_rerun: true,
})
export const CANCELLED = caseOf(
  'cancelled',
  analysisWith('done', 'cancelled', 'cancelled', 'cancelled'),
  { can_rerun: true },
)
/** A rerun that is in line, with the first result behind it. */
export const RERUNNING = caseOf(
  'analyzing',
  { ...WAITING, id: 'rerun', release: 2 },
  { previous_analyses: [listed(FIRST)] },
)
export const RERUN_FAILED = caseOf(
  'failed',
  { ...analysisWith('done', 'failed', 'skipped', 'skipped'), id: 'rerun', release: 2 },
  { can_rerun: true, previous_analyses: [listed(FIRST)] },
)
/** Three analyses with a result. */
export const THREE_RESULTS = caseOf('done', nothingFound('third', 3, 'The third explanation.'), {
  previous_analyses: [listed(SECOND), listed(FIRST)],
})

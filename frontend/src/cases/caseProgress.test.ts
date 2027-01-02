import { expect, test } from 'vitest'
import type { CaseRow } from '../api/types.ts'
import { ROW } from './testing/fakeApi.ts'
import { progressOf } from './caseProgress.ts'

test.each<[Partial<CaseRow>, string]>([
  [{}, 'No scans yet'],
  [{ scan_count: 4 }, '4 of 4 scans added'],
  [{ status: 'analyzing', current_step: 'find_tumor' }, 'Step 2 of 4: Find tumor'],
  [{ status: 'analyzing' }, ''],
  [{ status: 'failed', current_step: 'find_tumor' }, 'Find tumor didn’t finish'],
  [{ status: 'cancelled', current_step: 'identify_type' }, 'Stopped at Identify type'],
  [{ status: 'done', result: 'no_tumor_detected' }, 'No tumor region detected'],
])('%o reads as "%s"', (changes, words) => {
  expect(progressOf({ ...ROW, ...changes })).toBe(words)
})

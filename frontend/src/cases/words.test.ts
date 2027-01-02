import { expect, test } from 'vitest'
import type { CaseRow } from '../api/types.ts'
import { ROW } from './fakes.ts'
import { pagesToShow } from './pagesToShow.ts'
import { progressOf } from './words.ts'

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

test.each([
  [1, 2, [1, 2]],
  [2, 3, [1, 2, 3]],
  [1, 9, [1, 2, 9]],
  [5, 9, [1, 4, 5, 6, 9]],
])('on page %i of %i, the links are %o', (page, pages, shown) => {
  expect(pagesToShow(page, pages)).toEqual(shown)
})

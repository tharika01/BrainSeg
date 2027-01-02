import { act, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import type { Case, ScanProblem } from '../api/types.ts'
import { caseWith, reply, scanOf } from './testing/fakeApi.ts'
import { choose, renderCasePage } from './testing/renderCase.ts'

const ALL_FOUR = caseWith('t1', 't1_contrast', 't2', 'flair')
const MOVED: ScanProblem = {
  code: 'scans_do_not_line_up',
  scan_types: ['flair'],
  message: 'FLAIR doesn’t line up with your other scans.',
}
const TWICE: ScanProblem = {
  code: 'same_scan_twice',
  scan_types: ['t1', 't2'],
  message: 'You added the same scan to T1 and T2.',
}
const withProblems = (...problems: ScanProblem[]): Case => ({
  ...ALL_FOUR,
  scan_problems: problems,
})
const startBecause = (description: string) =>
  screen.queryByRole<HTMLButtonElement>('button', { name: 'Start analysis', description })

test.each([
  [MOVED, 'The scans need to line up first.'],
  [TWICE, 'Each row needs a different scan.'],
])('says what is wrong, and why the analysis can’t start: $code', async (problem, reason) => {
  await renderCasePage(withProblems(problem))
  expect(screen.getByRole('alert').textContent).toBe(problem.message)
  expect(startBecause(reason)?.disabled).toBe(true)
  expect(screen.getAllByRole('button', { name: /^Replace/ })).toHaveLength(4)
})

test('shows every problem', async () => {
  await renderCasePage(withProblems(TWICE, MOVED))
  expect(screen.getAllByRole('alert').map((alert) => alert.textContent)).toEqual([
    TWICE.message,
    MOVED.message,
  ])
})

test('a problem goes away once the scan is replaced', async () => {
  const { api, uploads } = await renderCasePage(withProblems(MOVED))
  const upload = await choose('FLAIR', uploads)
  api.mockImplementation(() => reply(200, ALL_FOUR))
  await act(async () => upload.answer(200, scanOf('flair', 'second')))
  expect(screen.queryByRole('alert')).toBeNull()
  expect(startBecause('The scans need to line up first.')).toBeNull()
})

test('what is wrong comes before what is missing', async () => {
  await renderCasePage({ ...withProblems(TWICE), missing_scans: ['flair'] })
  expect(startBecause('Each row needs a different scan.')).not.toBeNull()
  expect(screen.queryByText(/Still needed/)).toBeNull()
})

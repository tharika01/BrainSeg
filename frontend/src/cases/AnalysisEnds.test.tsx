import { act, cleanup, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Analysis, Case, StepStatus } from '../api/types.ts'
import { analysisWith, fakeApi, reply, WAITING_CASE } from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'

const NOTHING: Analysis = {
  ...analysisWith('done', 'done', 'skipped', 'done'),
  result: 'no_tumor_detected',
  explanation: 'We skipped Identify type, because there was no outline to study.',
}
const NOTHING_FOUND: Case = { ...WAITING_CASE, status: 'done', analysis: NOTHING }

const caseWith = (status: Case['status'], analysis: Analysis): Case => ({
  ...WAITING_CASE,
  status,
  analysis,
})

const open = async (shown: Case) => {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  showCasePage(shown.id)
  await act(() => vi.advanceTimersByTimeAsync(0))
  return api
}

const steps = () =>
  within(screen.getByRole('list', { name: 'Steps' }))
    .getAllByRole('listitem')
    .map((step) => step.textContent)

beforeEach(() => void vi.useFakeTimers())
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

test.each([
  [42.4, '42 ml outlined', 'It’s about 42 ml in size. Now we’re working out its type.'],
  [0.3, 'less than 1 ml outlined', 'It’s less than 1 ml in size. Now we’re working out its type.'],
])('finished steps say what they found: %d ml', async (size, words, sentence) => {
  const analysis = analysisWith('done', 'done', 'waiting', 'waiting')
  await open(caseWith('analyzing', { ...analysis, volume_ml: size }))

  expect(steps()).toEqual([
    'Check scans All four line up',
    `Find tumor ${words}`,
    'Identify type Waiting',
    'Explain Waiting',
  ])
  expect(screen.getByText(sentence)).toBeTruthy()
})

test('when nothing is outlined, the page says a tumor can still be missed', async () => {
  await open(NOTHING_FOUND)

  expect(screen.getByRole('heading', { level: 2, name: 'No tumor region detected' })).toBeTruthy()
  const words = document.querySelector('.analysis-now')?.textContent
  expect(words).toContain('This doesn’t mean the scan is healthy. A tumor can still be missed.')
  expect(words).toContain('We skipped Identify type, because there was no outline to study.')
  expect(words).toContain('This isn’t a diagnosis. A doctor should always read the scan.')
  expect(words).toContain('Result from release 1.')
  expect(screen.getByRole('heading', { level: 3, name: 'How we got here' })).toBeTruthy()
  expect(steps()).toEqual([
    'Check scans All four line up',
    'Find tumor Nothing outlined',
    'Identify type Skipped',
  ])
  expect(screen.queryByText('You can leave this page. The analysis carries on.')).toBeNull()
})

test('a made-up result says so instead of naming a release', async () => {
  await open(caseWith('done', { ...NOTHING, release: 0, is_made_up: true }))

  expect(screen.getByText('Made-up values.')).toBeTruthy()
  expect(screen.queryByText(/Result from release/)).toBeNull()
})

type Statuses = [StepStatus, StepStatus, StepStatus, StepStatus]
const FAILURES: [string, string, Statuses, string[]][] = [
  [
    'Check scans didn’t finish',
    'We couldn’t use the scans saved in this case. Create a new case and add all four again.',
    ['failed', 'skipped', 'skipped', 'skipped'],
    ['Check scans Failed', 'Find tumor Not run', 'Identify type Not run', 'Explain Not run'],
  ],
  [
    'Find tumor didn’t finish',
    'Something went wrong on our side. Your scans are saved.',
    ['done', 'failed', 'skipped', 'skipped'],
    [
      'Check scans All four line up',
      'Find tumor Failed',
      'Identify type Not run',
      'Explain Not run',
    ],
  ],
]
test.each(FAILURES)('a failed case names its step: %s', async (heading, text, statuses, rows) => {
  await open(caseWith('failed', analysisWith(...statuses)))

  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe(heading)
  expect(screen.getByText(text)).toBeTruthy()
  expect(steps()).toEqual(rows)
  expect(screen.getByText('Failed', { selector: '.status' }).classList).toContain('failed')
  // Rerun and Change scans come later. Until then nothing here may point at them.
  expect(screen.queryByRole('button', { name: /Rerun|Change scans/ })).toBeNull()
})

test('a screen reader hears how the analysis ends, because the same region changes', async () => {
  const api = await open(
    caseWith('analyzing', analysisWith('done', 'running', 'waiting', 'waiting')),
  )
  const region = document.querySelector('[aria-live="polite"]')
  expect(region?.textContent).toContain('Looking for a tumor')

  api.mockImplementation(() => reply(200, NOTHING_FOUND))
  await act(() => vi.advanceTimersByTimeAsync(2000))

  expect(document.querySelector('[aria-live="polite"]')).toBe(region)
  expect(region?.textContent).toContain('No tumor region detected')
})

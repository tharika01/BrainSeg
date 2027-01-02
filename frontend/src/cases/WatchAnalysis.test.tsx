import { act, cleanup, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Case, StepStatus } from '../api/types.ts'
import {
  analysisWith,
  fakeApi,
  refuse,
  rejectAsOffline,
  reply,
  replyLater,
  WAITING_CASE,
} from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'
import { pass } from './testing/time.ts'

const RECONNECTING =
  'We can’t reach BrainSeg right now. This is your last progress, and we’re reconnecting.'
const RUNNING: Case = {
  ...WAITING_CASE,
  analysis: analysisWith('done', 'running', 'waiting', 'waiting'),
}
const tab = { isHidden: false }

async function open(shown: Case) {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  showCasePage(shown.id)
  await pass(0)
  return api
}

async function showTab(isShown: boolean) {
  tab.isHidden = !isShown
  document.dispatchEvent(new Event('visibilitychange'))
  await pass(0)
}

beforeEach(() => {
  vi.useFakeTimers()
  tab.isHidden = false
  vi.spyOn(document, 'hidden', 'get').mockImplementation(() => tab.isHidden)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

test('a waiting case shows its four steps, and nothing that can’t be used yet', async () => {
  await open(WAITING_CASE)

  expect(screen.getByRole('heading', { level: 2, name: 'Waiting to start' })).toBeTruthy()
  expect(
    screen.getByText(
      'Your analysis is in line and will start by itself, so you can leave this page.',
    ),
  ).toBeTruthy()
  const steps = within(screen.getByRole('list', { name: 'Steps' })).getAllByRole('listitem')
  expect(steps.map((step) => step.textContent)).toEqual([
    'Check scans Waiting',
    'Find tumor Waiting',
    'Identify type Waiting',
    'Explain Waiting',
  ])
  expect(screen.getByText('Analyzing')).toBeTruthy()
  expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
    'Cancel analysis',
  ])
  expect(screen.queryByText('Made-up values.')).toBeNull()
})

const HEADINGS: [string, [StepStatus, StepStatus, StepStatus, StepStatus]][] = [
  ['Checking your scans', ['running', 'waiting', 'waiting', 'waiting']],
  ['Looking for a tumor', ['done', 'running', 'waiting', 'waiting']],
  ['We found an area that looks like a tumor', ['done', 'done', 'waiting', 'waiting']],
  ['We found an area that looks like a tumor', ['done', 'done', 'running', 'waiting']],
  ['Almost done', ['done', 'done', 'done', 'running']],
]
test.each(HEADINGS)('the heading says what is happening: %s (%j)', async (heading, statuses) => {
  await open({ ...WAITING_CASE, analysis: analysisWith(...statuses) })

  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe(heading)
  expect(screen.getByText('You can leave this page. The analysis carries on.')).toBeTruthy()
})

test('the size of the area is rounded and given once it is known', async () => {
  const analysis = { ...analysisWith('done', 'done', 'running', 'waiting'), volume_ml: 41.96 }
  await open({ ...WAITING_CASE, analysis })

  expect(
    screen.getByText(
      'It’s about 42 ml in size, and its outline is shown on the scan. Now we’re working out its type.',
    ),
  ).toBeTruthy()
})

test.each([
  ['everything', 'Made-up values.'],
  ['type', 'The outline is from a real model. The tumor type is made up.'],
] as const)('made-up models are labelled: %s', async (madeUp, label) => {
  const analysis = { ...analysisWith('waiting', 'waiting', 'waiting', 'waiting'), made_up: madeUp }
  await open({ ...WAITING_CASE, analysis })

  expect(screen.getByText(label)).toBeTruthy()
})

test('it asks every second while the case waits, and twice a second while a step runs', async () => {
  const api = await open(WAITING_CASE)
  await pass(999)
  expect(api).toHaveBeenCalledTimes(1)
  api.mockImplementation(() => reply(200, RUNNING))
  await pass(1)
  expect(api).toHaveBeenCalledTimes(2)
  expect(screen.getByRole('heading', { name: 'Checking your scans' })).toBeTruthy()

  await pass(499)
  expect(api).toHaveBeenCalledTimes(2)
  await pass(1)
  expect(api).toHaveBeenCalledTimes(3)
  await pass(500)
  expect(api).toHaveBeenCalledTimes(4)
})

const heading = () => screen.getByRole('heading', { level: 2 }).textContent
const DONE: Case = {
  ...WAITING_CASE,
  status: 'done',
  analysis: {
    ...analysisWith('done', 'done', 'done', 'done'),
    result: 'astrocytoma',
    volume_ml: 42,
    outline_url: '/outline',
  },
}

test('every step is shown in turn, even when all of them end between two answers', async () => {
  const api = await open(WAITING_CASE)
  api.mockImplementation(() => reply(200, DONE))
  await pass(1000)
  const headings = []
  for (let step = 0; step < 5; step++) {
    headings.push(heading())
    // Nothing is said before the step that found it.
    expect(screen.queryAllByText(/42 ml/).length > 0).toBe(step >= 2)
    // oxlint-disable-next-line no-await-in-loop -- time passes one step after another
    await pass(700)
  }

  expect(headings).toEqual([
    'Checking your scans',
    'Looking for a tumor',
    'We found an area that looks like a tumor',
    'Almost done',
    'Astrocytoma, IDH-mutant',
  ])
  expect(screen.getByText('Done', { selector: '.status' })).toBeTruthy()
})

test('a skipped step is never shown running', async () => {
  const api = await open(RUNNING)
  await pass(300)
  const analysis = analysisWith('done', 'done', 'skipped', 'done')
  const nothing = { ...analysis, result: 'no_tumor_detected' }
  api.mockImplementation(() => reply(200, { ...DONE, analysis: nothing }))
  await pass(200)
  expect(heading()).toBe('Looking for a tumor')

  await pass(200)
  expect(heading()).toBe('No tumor region detected')
})

test('a finished case opens at its result, and a failure shows at once', async () => {
  await open(DONE)
  expect(heading()).toBe('Astrocytoma, IDH-mutant')
  cleanup()

  const api = await open(WAITING_CASE)
  const analysis = analysisWith('done', 'failed', 'skipped', 'skipped')
  api.mockImplementation(() => reply(200, { ...WAITING_CASE, status: 'failed', analysis }))
  await pass(1000)
  expect(heading()).toBe('Find tumor didn’t finish')
})

test('it asks one question at a time, however slow the answer', async () => {
  const api = await open(RUNNING)
  const slow = replyLater()
  api.mockReturnValueOnce(slow.promise)
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(2)

  await act(async () => slow.answer(await reply(200, RUNNING)))
  await pass(500)
  expect(api).toHaveBeenCalledTimes(3)
})

test('a hidden tab stops asking, and asks at once when someone returns', async () => {
  const api = await open(RUNNING)
  await showTab(false)
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(1)

  await showTab(true)
  expect(api).toHaveBeenCalledTimes(2)
  await pass(500)
  expect(api).toHaveBeenCalledTimes(3)
})

test('an answer that arrives in a hidden tab doesn’t start the questions again', async () => {
  const api = await open(RUNNING)
  const slow = replyLater()
  api.mockReturnValueOnce(slow.promise)
  await pass(2000)
  await showTab(false)
  await act(async () => slow.answer(await reply(200, RUNNING)))
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(2)
})

test.each(['done', 'failed', 'cancelled'] as const)('it stops once the case is %s', async (end) => {
  const api = await open(RUNNING)
  api.mockImplementation(() => reply(200, { ...RUNNING, status: end }))
  await pass(2000)
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(2)

  // It may have been rerun in another tab, so returning to this one asks once.
  await showTab(false)
  await showTab(true)
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(3)
})

test('a draft is not asked about again', async () => {
  const api = await open({ ...WAITING_CASE, status: 'draft', analysis: null })
  await pass(60_000)
  await showTab(false)
  await showTab(true)
  expect(api).toHaveBeenCalledTimes(1)
})

test('leaving the page stops the questions', async () => {
  const api = await open(RUNNING)
  cleanup()
  await pass(60_000)
  expect(api).toHaveBeenCalledTimes(1)
})

test.each([
  ['the connection is lost', rejectAsOffline],
  ['Postgres is down', () => refuse(503, 'storage_unavailable', 'We couldn’t open this case.')],
])('when %s, the last progress stays and then catches up', async (_, fail) => {
  const api = await open(RUNNING)
  api.mockImplementation(fail)
  await pass(2000)

  expect(screen.getByRole('status').textContent).toBe(RECONNECTING)
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByRole('heading', { name: 'Looking for a tumor' })).toBeTruthy()

  await pass(5000)
  expect(api).toHaveBeenCalledTimes(3)
  const analysis = analysisWith('done', 'done', 'done', 'running')
  api.mockImplementation(() => reply(200, { ...RUNNING, analysis }))
  await pass(5000)
  expect(screen.getByRole('heading', { name: 'Almost done' })).toBeTruthy()
  expect(screen.queryByText(RECONNECTING)).toBeNull()
})

const SILENT: [string, Case][] = [
  ['the case waits', WAITING_CASE],
  ['a step runs', RUNNING],
]
test.each(SILENT)('when no worker is there while %s, it says so until one is', async (_, shown) => {
  const api = await open(shown)
  const live = screen.getByRole('heading', { level: 2 }).closest('[aria-live="polite"]')
  const stepsBefore = screen.getByRole('list', { name: 'Steps' }).textContent
  const before = live?.textContent
  const silent = shown.analysis && { ...shown.analysis, service_responding: false }
  api.mockImplementation(() => reply(200, { ...shown, analysis: silent }))
  await pass(5000)

  // Said in the part a screen reader listens to, with the steps left as they were.
  expect(live?.textContent).toBe(
    'The analysis service isn’t responding' +
      'Your scans are saved. Your analysis will continue when the service is back.',
  )
  expect(screen.getByRole('list', { name: 'Steps' }).textContent).toBe(stepsBefore)
  expect(screen.getByRole('button', { name: 'Cancel analysis' })).toBeTruthy()
  expect(screen.queryByText(RECONNECTING)).toBeNull()

  api.mockImplementation(() => reply(200, shown))
  await pass(5000)
  expect(live?.textContent).toBe(before)
})

test('a case deleted in another tab says so, and the questions stop', async () => {
  const api = await open(RUNNING)
  const gone = 'We couldn’t find this case. It may have been deleted.'
  api.mockImplementation(() => refuse(404, 'case_not_found', gone))
  await pass(2000)
  await pass(60_000)

  expect(screen.getByRole('alert').textContent).toContain(gone)
  expect(screen.queryByRole('list', { name: 'Steps' })).toBeNull()
  expect(api).toHaveBeenCalledTimes(2)
})

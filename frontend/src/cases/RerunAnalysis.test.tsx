import { act, cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Case } from '../api/types.ts'
import {
  fakeApi,
  READY_CASE,
  refuse,
  rejectAsOffline,
  reply,
  replyLater,
} from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'
import {
  CANCELLED,
  FAILED,
  NEWER_MODELS,
  ONE_RESULT,
  RERUN_FAILED,
  RERUNNING,
} from './testing/reruns.ts'

const WHY = 'Different models are in use now. You can run this case again with them.'
const now: { shown: Case; started: () => Promise<Response> } = {
  shown: FAILED,
  started: () => reply(202, RERUNNING),
}
/** The API starts a rerun, and shows it from then on. */
const startRerun = (id = 'rerun') => {
  now.shown = { ...RERUNNING, analysis: RERUNNING.analysis && { ...RERUNNING.analysis, id } }
  return reply(202, now.shown)
}
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const rerunButton = () => screen.queryByRole('button', { name: 'Rerun analysis' })
const heading = () => screen.getByRole('heading', { level: 2 })

async function open(shown: Case, started = () => startRerun()) {
  now.shown = shown
  now.started = started
  const api = fakeApi().mockImplementation((_, options) =>
    options?.method === 'POST' ? now.started() : reply(200, now.shown),
  )
  showCasePage(shown.id)
  await pass(0)
  return { sent: () => api.mock.calls.filter(([, options]) => options?.method === 'POST') }
}

async function pressRerun() {
  const button = screen.getByRole('button', { name: 'Rerun analysis' })
  button.focus()
  act(() => button.click())
  await pass(0)
}

beforeEach(() => void vi.useFakeTimers())
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

test.each([FAILED, CANCELLED])('a $status case can be rerun in one press', async (shown) => {
  const { sent } = await open(shown)
  expect(screen.queryByText(WHY)).toBeNull()

  await pressRerun()

  expect(sent()).toEqual([[`/api/cases/${shown.id}/analyze`, expect.anything()]])
  expect(heading().textContent).toBe('Waiting to start')
  expect(document.activeElement).toBe(heading())
  expect(rerunButton()).toBeNull()
})

test('a finished case says why it can be run again', async () => {
  await open(NEWER_MODELS)
  expect(screen.getByText(WHY)).toBeTruthy()
  expect(rerunButton()).toBeTruthy()
})

test.each([
  ['finished with the models in use', ONE_RESULT],
  ['failed with no models in use', { ...FAILED, can_rerun: false }],
  ['still being analyzed', RERUNNING],
  ['a draft', READY_CASE],
])('there is no Rerun on a case that is %s', async (_, shown) => {
  await open(shown)
  expect(rerunButton()).toBeNull()
  expect(screen.queryByText(WHY)).toBeNull()
})

test('a second rerun on the same page moves the focus to the heading again', async () => {
  await open(FAILED)
  await pressRerun()
  now.shown = RERUN_FAILED
  await pass(5000)
  now.started = () => startRerun('another')

  await pressRerun()

  expect(heading().textContent).toBe('Waiting to start')
  expect(document.activeElement).toBe(heading())
})

test('pressing again while it starts sends nothing more', async () => {
  const later = replyLater()
  const { sent } = await open(FAILED, () => later.promise)
  await pressRerun()
  const starting = screen.getByRole('button', { name: 'Starting…' })
  act(() => starting.click())
  await pass(0)

  expect(sent()).toHaveLength(1)
  expect(document.activeElement).toBe(starting)
})

test('a rerun that couldn’t be saved says so beside the button, and can be pressed again', async () => {
  const words = 'We couldn’t start the analysis. Please try again.'
  await open(FAILED, () => refuse(503, 'storage_unavailable', words))
  await pressRerun()
  expect(screen.getByText(words).closest('.next-buttons')).toBeTruthy()

  now.started = () => startRerun()
  await pressRerun()
  expect(heading().textContent).toBe('Waiting to start')
  expect(screen.queryByText(words)).toBeNull()
})

test('out of reach, it keeps the page and the button', async () => {
  await open(FAILED, rejectAsOffline)
  await pressRerun()
  expect(heading().textContent).toBe('Find tumor didn’t finish')
  expect(rerunButton()).toBeTruthy()
  expect(document.querySelector('.refused')).toBeTruthy()
})

test('when another tab was first, the page says so and shows what is true now', async () => {
  const words = 'This case already has a result from the models in use.'
  await open(NEWER_MODELS, () => {
    now.shown = ONE_RESULT
    return refuse(409, 'already_analyzed', words)
  })
  await pressRerun()
  await pass(0)

  expect(screen.getByRole('alert').textContent).toContain(words)
  expect(rerunButton()).toBeNull()
})

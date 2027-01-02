import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Analysis, Case } from '../api/types.ts'
import { App } from '../App.tsx'
import { analysisWith, fakeApi, letDialogsOpen, refuse, reply } from './testing/fakeApi.ts'
import { stepRows } from './testing/renderCase.ts'
import {
  FIRST,
  ONE_RESULT,
  RERUN_FAILED,
  RERUNNING,
  SECOND,
  THREE_RESULTS,
} from './testing/reruns.ts'

const CASE = `#cases/${ONE_RESULT.id}`
const now: { shown: Case; previous: () => Promise<Response> } = {
  shown: ONE_RESULT,
  previous: () => reply(200, FIRST),
}
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const link = (name: string) => screen.queryByRole<HTMLAnchorElement>('link', { name })
const viewPrevious = () => link('View previous analysis')
const heading = () => screen.getByRole('heading', { level: 2 }).textContent
const status = () => document.querySelector('.status')?.textContent

async function goTo(address: string) {
  window.location.hash = address
  window.dispatchEvent(new HashChangeEvent('hashchange'))
  await pass(0)
}

/** Open an address in the whole website, with made-up replies. */
async function open(shown: Case, address = CASE, previous = () => reply(200, FIRST)) {
  now.shown = shown
  now.previous = previous
  const api = fakeApi().mockImplementation((path, options) => {
    if (options?.method === 'POST') {
      return reply(200, now.shown)
    }
    if (path.endsWith('/analyses/second')) {
      return reply(200, SECOND)
    }
    return path.includes('/analyses/') ? now.previous() : reply(200, now.shown)
  })
  window.location.hash = address
  // As main.tsx does it. It runs the effects of anything new twice, which shows misplaced focus.
  render(<App />, { reactStrictMode: true })
  await pass(0)
  return api
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('scrollTo', vi.fn<() => void>())
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  letDialogsOpen()
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

test('the link appears only when an earlier analysis has a result', async () => {
  await open(ONE_RESULT)
  expect(viewPrevious()).toBeNull()

  cleanup()
  await open(RERUN_FAILED)
  expect(viewPrevious()?.getAttribute('href')).toBe(`${CASE}/analyses/first`)
})

test('a previous analysis shows what is its own, marked with its release', async () => {
  await open(RERUN_FAILED)
  await goTo(viewPrevious()?.getAttribute('href') ?? '')

  expect(screen.getByText('Previous analysis, from release 1.')).toBeTruthy()
  expect(heading()).toBe('No tumor region detected')
  expect(screen.getByText('The first explanation.')).toBeTruthy()
  expect(screen.getByText('Result from release 1.')).toBeTruthy()
  expect(stepRows()).toEqual([
    'Check scans All four line up',
    'Find tumor Nothing outlined',
    'Identify type Skipped',
  ])
  // The case is still about its newest analysis, which is the only one that can be run again.
  expect(status()).toBe('Failed')
  expect(screen.queryByRole('button', { name: 'Rerun analysis' })).toBeNull()
  expect(viewPrevious()).toBeNull()

  await goTo(link('Show newest')?.getAttribute('href') ?? '')
  expect(heading()).toBe('Find tumor didn’t finish')
  expect(link('Show newest')).toBeNull()
})

test('a made-up result says so, whatever the newest one is', async () => {
  await open(RERUN_FAILED, `${CASE}/analyses/first`, () =>
    reply(200, { ...FIRST, made_up: 'everything' }),
  )
  expect(screen.getByText('Made-up values. Result from release 1.')).toBeTruthy()
})

test('opened straight at its address, the page goes on watching the newest', async () => {
  await open(RERUNNING, `${CASE}/analyses/first`)
  expect(heading()).toBe('No tumor region detected')
  expect(status()).toBe('Analyzing')

  now.shown = RERUN_FAILED
  await pass(5000)

  expect(status()).toBe('Failed')
  expect(heading()).toBe('No tumor region detected')
})

test('going back and forth shows a rerun that was started elsewhere', async () => {
  await open(THREE_RESULTS, `${CASE}/analyses/first`)
  now.shown = RERUNNING
  await goTo(CASE)

  expect(heading()).toBe('Waiting to start')
})

test('every earlier result can be reached, one after another', async () => {
  await open(THREE_RESULTS)
  await goTo(viewPrevious()?.getAttribute('href') ?? '')
  expect(screen.getByText('Previous analysis, from release 2.')).toBeTruthy()
  expect(screen.getByText('The second explanation.')).toBeTruthy()

  await goTo(viewPrevious()?.getAttribute('href') ?? '')
  expect(screen.getByText('Previous analysis, from release 1.')).toBeTruthy()
  expect(screen.getByText('The first explanation.')).toBeTruthy()
  expect(viewPrevious()).toBeNull()
})

test('the newest analysis is never called a previous one', async () => {
  await open(THREE_RESULTS, `${CASE}/analyses/third`)
  expect(screen.getByText('The third explanation.')).toBeTruthy()
  expect(link('Show newest')).toBeNull()
})

test.each<[string, Analysis]>([
  ['Find tumor didn’t finish', analysisWith('done', 'failed', 'skipped', 'skipped')],
  ['You cancelled this analysis', analysisWith('done', 'cancelled', 'cancelled', 'cancelled')],
])('an old address of an analysis without a result still opens: %s', async (title, ended) => {
  await open(THREE_RESULTS, `${CASE}/analyses/ended`, () => reply(200, { ...ended, id: 'ended' }))
  expect(heading()).toBe(title)
  expect(link('Show newest')).toBeTruthy()
})

test('an analysis that isn’t there leads back to the newest', async () => {
  const words = 'We couldn’t find this analysis. Go back to the case and open it from there.'
  await open(ONE_RESULT, `${CASE}/analyses/gone`, () => refuse(404, 'analysis_not_found', words))

  expect(screen.getByRole('alert').textContent).toContain(words)
  expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull()
  expect(link('Show newest')?.getAttribute('href')).toBe(CASE)
})

test('a failed request can be tried again', async () => {
  const words = 'We couldn’t open this analysis. Please try again.'
  await open(RERUN_FAILED, `${CASE}/analyses/first`, () =>
    refuse(503, 'storage_unavailable', words),
  )
  expect(screen.getByRole('alert').textContent).toContain(words)

  now.previous = () => reply(200, FIRST)
  act(() => screen.getByRole('button', { name: 'Try again' }).click())
  await pass(0)
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByText('The first explanation.')).toBeTruthy()
})

test('a press from before doesn’t pull the focus along to another analysis', async () => {
  await open(RERUN_FAILED)
  now.shown = RERUNNING
  act(() => screen.getByRole('button', { name: 'Rerun analysis' }).click())
  await pass(0)
  expect(document.activeElement?.textContent).toBe('Waiting to start')

  await goTo(viewPrevious()?.getAttribute('href') ?? '')
  expect(document.activeElement).toBe(screen.getByRole('main'))
  await goTo(CASE)
  expect(document.activeElement).toBe(screen.getByRole('main'))
})

test('cancelling the newest from here keeps the page, and the keyboard on it', async () => {
  await open(RERUNNING, `${CASE}/analyses/first`)
  act(() => screen.getByRole('button', { name: 'Cancel analysis' }).click())
  now.shown = { ...RERUN_FAILED, status: 'cancelled' }
  const buttons = screen.getAllByRole('button', { name: 'Cancel analysis' })
  act(() => buttons.at(-1)?.click())
  await pass(0)

  expect(status()).toBe('Cancelled')
  expect(heading()).toBe('No tumor region detected')
  expect(document.activeElement).toBe(link('Show newest'))
})

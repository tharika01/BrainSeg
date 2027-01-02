import { act, cleanup, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Analysis, Case, StepStatus } from '../api/types.ts'
import {
  analysisWith,
  fakeApi,
  letDialogsOpen,
  pressEscape,
  READY_CASE,
  refuse,
  rejectAsOffline,
  reply,
  replyLater,
  WAITING_CASE,
} from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'

const TOO_LATE = 'The analysis finished before it could be cancelled.'
const ADDRESS = `/api/cases/${WAITING_CASE.id}/cancel`
type Statuses = [StepStatus, StepStatus, StepStatus, StepStatus]

const caseWith = (
  status: Case['status'],
  statuses: Statuses,
  more: Partial<Analysis> = {},
): Case => ({ ...WAITING_CASE, status, analysis: { ...analysisWith(...statuses), ...more } })

const RUNNING = caseWith('analyzing', ['done', 'running', 'waiting', 'waiting'])
const CANCELLED = caseWith('cancelled', ['done', 'cancelled', 'cancelled', 'cancelled'])
const FINISHED = caseWith('done', ['done', 'done', 'skipped', 'done'], {
  result: 'no_tumor_detected',
  explanation: 'We skipped Identify type, because there was no outline to study.',
})
const FAILED = caseWith('failed', ['done', 'failed', 'skipped', 'skipped'])

const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const dialog = () => screen.queryByRole('dialog', { name: 'Cancel this analysis?' })
const inDialog = (name: string) =>
  within(screen.getByRole('dialog')).getByRole<HTMLButtonElement>('button', { name })
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const heading = () => screen.getByRole('heading', { level: 2 })

async function press(pressed: HTMLElement) {
  pressed.focus()
  act(() => pressed.click())
  await pass(0)
}

/** Open a case. Cancelling gets `cancelled`, and asking for the case gets `later` after that. */
async function open(shown: Case, cancelled = () => reply(200, CANCELLED), later = CANCELLED) {
  const now = { shown }
  const api = fakeApi().mockImplementation((_, options) => {
    if (options?.method === 'POST') {
      now.shown = later
      return cancelled()
    }
    return reply(200, now.shown)
  })
  showCasePage(shown.id)
  await pass(0)
  return { api, now }
}

async function ask(...given: Parameters<typeof open>) {
  const page = await open(...given)
  await press(button('Cancel analysis'))
  return page
}

const cancelsSent = (api: ReturnType<typeof fakeApi>) =>
  api.mock.calls.filter(([, options]) => options?.method === 'POST')

beforeEach(() => {
  vi.useFakeTimers()
  letDialogsOpen()
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

const EVERY_STEP: Statuses[] = [
  ['waiting', 'waiting', 'waiting', 'waiting'],
  ['running', 'waiting', 'waiting', 'waiting'],
  ['done', 'running', 'waiting', 'waiting'],
  ['done', 'done', 'waiting', 'waiting'],
  ['done', 'done', 'running', 'waiting'],
  ['done', 'done', 'done', 'running'],
]
test.each(EVERY_STEP)('Cancel analysis is offered at %s, %s, %s, %s', async (...statuses) => {
  await open(caseWith('analyzing', statuses))

  expect(screen.getAllByRole('button').map(({ textContent }) => textContent)).toEqual([
    'Cancel analysis',
  ])
})

test.each([CANCELLED, FINISHED, FAILED, READY_CASE])(
  'there is nothing to cancel in a case that is $status',
  async (shown) => {
    await open(shown)
    expect(screen.queryByRole('button', { name: 'Cancel analysis' })).toBeNull()
  },
)

test('it asks first, and starts on the button that changes nothing', async () => {
  const { api } = await ask(RUNNING)

  expect(dialog()).toBeTruthy()
  expect(
    screen.getByText('It stops now. Your scans stay in the case, and you can rerun it later.'),
  ).toBeTruthy()
  expect(document.activeElement).toBe(inDialog('Keep going'))
  expect(cancelsSent(api)).toEqual([])
})

test('Keep going sends nothing, and the page carries on', async () => {
  const { api } = await ask(RUNNING)
  await press(inDialog('Keep going'))
  await pass(2000)

  expect(dialog()).toBeNull()
  expect(cancelsSent(api)).toEqual([])
  expect(heading().textContent).toBe('Looking for a tumor')
  expect(document.activeElement).not.toBe(heading())
})

test('Escape is the same as Keep going', async () => {
  const { api } = await ask(RUNNING)
  act(() => void pressEscape(screen.getByRole('dialog')))

  expect(dialog()).toBeNull()
  expect(cancelsSent(api)).toEqual([])
})

test('someone who kept going isn’t told that it finished first', async () => {
  const { now } = await ask(RUNNING)
  await press(inDialog('Keep going'))
  now.shown = FINISHED
  await pass(2000)

  expect(heading().textContent).toBe('No tumor region detected')
  expect(screen.queryByText(TOO_LATE)).toBeNull()
})

test('cancelling shows the cancelled case, and moves the focus to its heading', async () => {
  const { api } = await ask(RUNNING)
  await press(inDialog('Cancel analysis'))

  expect(cancelsSent(api)).toEqual([[ADDRESS, { method: 'POST' }]])
  expect(dialog()).toBeNull()
  expect(heading().textContent).toBe('You cancelled this analysis')
  expect(document.activeElement).toBe(heading())
  expect(screen.getByText('Cancelled', { selector: '.status' })).toBeTruthy()
  expect(button('Rename')).toBeTruthy()
  expect(button('Delete').disabled).toBe(false)
  expect(screen.queryByText(TOO_LATE)).toBeNull()
  const asked = api.mock.calls.length
  await pass(60_000)
  expect(api.mock.calls).toHaveLength(asked)
})

test('the focus moves even when Start was pressed on the same page', async () => {
  const api = fakeApi().mockImplementation(() => reply(200, READY_CASE))
  showCasePage(READY_CASE.id)
  await pass(0)
  api.mockImplementation(() => reply(200, WAITING_CASE))
  await press(button('Start analysis'))
  await press(button('Cancel analysis'))
  api.mockImplementation(() => reply(200, CANCELLED))
  await press(inDialog('Cancel analysis'))

  expect(heading().textContent).toBe('You cancelled this analysis')
  expect(document.activeElement).toBe(heading())
})

const PAGES: [string, Statuses, number | null, string, string[]][] = [
  [
    'without an outline',
    ['done', 'cancelled', 'cancelled', 'cancelled'],
    null,
    'The outline wasn’t finished, so there is no result. Your scans are saved.',
    [
      'Check scans All four line up',
      'Find tumor Cancelled',
      'Identify type Cancelled',
      'Explain Cancelled',
    ],
  ],
  [
    'with an outline',
    ['done', 'done', 'cancelled', 'cancelled'],
    42.4,
    'The outline was finished, so you can still see it. There is no tumor type.',
    [
      'Check scans All four line up',
      'Find tumor 42 ml outlined',
      'Identify type Cancelled',
      'Explain Cancelled',
    ],
  ],
]
test.each(PAGES)('a case cancelled %s', async (_, statuses, size, sentence, rows) => {
  await open(caseWith('cancelled', statuses, { volume_ml: size }))

  expect(heading().textContent).toBe('You cancelled this analysis')
  expect(screen.getByText(sentence)).toBeTruthy()
  const steps = within(screen.getByRole('list', { name: 'Steps' })).getAllByRole('listitem')
  expect(steps.map((step) => step.textContent)).toEqual(rows)
  // Change scans comes later. Until then nothing here may point at it.
  expect(screen.queryByText(/change scans/i)).toBeNull()
  // Opening it later is not the moment to move someone's focus.
  expect(document.activeElement).toBe(document.body)
})

test('when the analysis finished first, the result shows with a note that says so', async () => {
  await ask(RUNNING, () => reply(200, FINISHED), FINISHED)
  const note = screen.getByRole('status')
  await press(inDialog('Cancel analysis'))

  expect(dialog()).toBeNull()
  // The same element as before, so a screen reader reads out what is new in it.
  expect(screen.getByRole('status')).toBe(note)
  expect(note.textContent).toBe(TOO_LATE)
  expect(heading().textContent).toBe('No tumor region detected')
  expect(document.activeElement).toBe(heading())
})

test.each([
  ['finishes', FINISHED, TOO_LATE],
  ['fails', FAILED, ''],
  ['is cancelled in another tab', CANCELLED, ''],
])('the question closes when the analysis %s meanwhile', async (_, ended, note) => {
  const { api, now } = await ask(RUNNING)
  now.shown = ended
  await pass(2000)

  expect(dialog()).toBeNull()
  expect(screen.getByRole('status').textContent).toBe(note)
  expect(document.activeElement).toBe(heading())
  expect(cancelsSent(api)).toEqual([])
})

test('progress goes on behind the question, and leaves the focus alone', async () => {
  const { now } = await ask(RUNNING)
  now.shown = caseWith('analyzing', ['done', 'done', 'running', 'waiting'])
  await pass(2000)

  expect(screen.getByText('Now we’re working out its type.')).toBeTruthy()
  expect(dialog()).toBeTruthy()
  expect(document.activeElement).toBe(inDialog('Keep going'))
})

test('while it is being cancelled, nothing suggests it can still be kept', async () => {
  const cancelling = replyLater()
  const { api } = await ask(RUNNING, () => cancelling.promise, RUNNING)
  await press(inDialog('Cancel analysis'))

  expect(inDialog('Cancelling…').disabled).toBe(true)
  expect(inDialog('Keep going').disabled).toBe(true)
  expect(pressEscape(screen.getByRole('dialog'))).toBe(true)
  expect(dialog()).toBeTruthy()
  expect(cancelsSent(api)).toHaveLength(1)
})

test.each([
  ['storage_unavailable', 'We couldn’t cancel the analysis. Please try again.'],
  ['unexpected_error', 'Something went wrong on our side. Please try again.'],
])('%s is said in the box, and cancelling can be tried again', async (code, message) => {
  const { api } = await ask(RUNNING, () => refuse(503, code, message), RUNNING)
  await press(inDialog('Cancel analysis'))

  expect(within(screen.getByRole('dialog')).getByRole('alert').textContent).toBe(message)
  expect(document.activeElement).toBe(inDialog('Keep going'))

  api.mockImplementation(() => reply(200, CANCELLED))
  await press(inDialog('Cancel analysis'))
  expect(heading().textContent).toBe('You cancelled this analysis')
})

test('after a lost reply, the page finds out by itself that it was cancelled', async () => {
  await ask(RUNNING, rejectAsOffline)
  await press(inDialog('Cancel analysis'))
  expect(within(screen.getByRole('dialog')).getByRole('alert').textContent).toBe(
    'We couldn’t reach BrainSeg. Check your connection, then try again.',
  )

  await pass(2000)
  expect(dialog()).toBeNull()
  expect(heading().textContent).toBe('You cancelled this analysis')
})

test('a case that became a draft in another tab says there is nothing to cancel', async () => {
  const message = 'There is no analysis to cancel.'
  await ask(RUNNING, () => refuse(409, 'not_analyzing', message), READY_CASE)
  await press(inDialog('Cancel analysis'))

  expect(dialog()).toBeNull()
  expect(screen.getByRole('alert').textContent).toBe(message)
  expect(button('Start analysis').disabled).toBe(false)
})

test('a case deleted in another tab says so', async () => {
  const gone = 'We couldn’t find this case. It may have been deleted.'
  const { api } = await ask(RUNNING)
  api.mockImplementation(() => refuse(404, 'case_not_found', gone))
  await press(inDialog('Cancel analysis'))

  expect(dialog()).toBeNull()
  expect(screen.getByRole('alert').textContent).toContain(gone)
})

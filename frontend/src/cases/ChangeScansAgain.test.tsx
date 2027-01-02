import { act, cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test } from 'vitest'
import type { Case, StepStatus } from '../api/types.ts'
import {
  analysisWith,
  fakeApi,
  fakeUploads,
  letDialogsOpen,
  READY_CASE,
  refuse,
  rejectAsOffline,
  reply,
  replyLater,
  scanOf,
  WAITING_CASE,
} from './testing/fakeApi.ts'
import { choose, showCasePage } from './testing/renderCase.ts'

const ADDRESS = `/api/cases/${READY_CASE.id}/change-scans`
const ADVICE = 'Replace the scan that’s wrong, then start again.'
type Statuses = [StepStatus, StepStatus, StepStatus, StepStatus]

const ended = (status: Case['status'], ...statuses: Statuses): Case => ({
  ...WAITING_CASE,
  status,
  can_change_scans: true,
  analysis: analysisWith(...statuses),
})
const FAILED = ended('failed', 'done', 'failed', 'skipped', 'skipped')
const CANCELLED = ended('cancelled', 'done', 'cancelled', 'cancelled', 'cancelled')
const UNUSABLE = ended('failed', 'failed', 'skipped', 'skipped', 'skipped')
const WITH_NEW_T2: Case = {
  ...READY_CASE,
  scans: READY_CASE.scans.map((scan) => (scan.scan_type === 't2' ? scanOf('t2', 'second') : scan)),
}

const changeButton = () => screen.getByRole('button', { name: 'Change scans' })
const startButton = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Start analysis' })
const scanList = () => screen.getByRole('list', { name: 'Scans' })

afterEach(cleanup)

/** Open a case that has ended. Every POST gets `changed`, and asking for the case gets `later`. */
async function open(shown: Case, changed = () => reply(200, READY_CASE), later = READY_CASE) {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  const uploads = fakeUploads()
  showCasePage(shown.id)
  await screen.findByRole('list', { name: 'Steps' })
  api.mockImplementation((_, options) =>
    options?.method === 'POST' ? changed() : reply(200, later),
  )
  return { api, uploads }
}

test.each([FAILED, CANCELLED])(
  'a case that is $status becomes a draft with its four scans',
  async (shown) => {
    const { api } = await open(shown)
    await userEvent.click(changeButton())

    expect(api.mock.calls.filter(([, options]) => options?.method === 'POST')).toEqual([
      [ADDRESS, { method: 'POST' }],
    ])
    expect(screen.getByText('Draft', { selector: '.status' })).toBeTruthy()
    expect(within(scanList()).getAllByText('Replace')).toHaveLength(4)
    expect(startButton().disabled).toBe(false)
    // Nothing of the old analysis is left, and the scans needn't be asked for again.
    expect(screen.queryByRole('list', { name: 'Steps' })).toBeNull()
    expect(screen.queryByText(/Add four scans/)).toBeNull()
  },
)

test('the focus moves to the scans, and the page says what to do with them', async () => {
  await open(FAILED)
  await userEvent.click(changeButton())

  const advice = screen.getByText(ADVICE)
  expect(document.activeElement).toBe(scanList())
  expect(scanList().getAttribute('aria-describedby')).toBe(advice.id)
  expect(startButton().getAttribute('aria-describedby')).toBe(advice.id)
})

test('the advice goes once a scan is replaced, and Start opens a new analysis', async () => {
  const { api, uploads } = await open(FAILED)
  await userEvent.click(changeButton())
  api.mockImplementation(() => reply(200, WITH_NEW_T2))
  const upload = await choose('T2', uploads)
  await act(async () => {
    upload.answer(200, scanOf('t2', 'second'))
    await Promise.resolve()
  })
  await screen.findByRole('button', { name: 'Start analysis' })
  expect(screen.queryByText(ADVICE)).toBeNull()

  api.mockImplementation(() => reply(202, WAITING_CASE))
  await userEvent.click(startButton())
  const heading = await screen.findByRole('heading', { level: 2, name: 'Waiting to start' })
  expect(document.activeElement).toBe(heading)
})

test.each([
  [true, true, ['Rerun analysis', 'Change scans']],
  [false, true, ['Change scans']],
  [true, false, ['Rerun analysis']],
])('can rerun %s, can change scans %s: %s', async (canRerun, canChange, names) => {
  await open({ ...FAILED, can_rerun: canRerun, can_change_scans: canChange })
  const group = document.querySelector('.next-buttons')
  expect(Array.from(group?.children ?? [], ({ textContent }) => textContent)).toEqual(names)
  const advice = 'Rerun the analysis. If it fails again, check that the scans are the right ones.'
  expect(screen.queryAllByText(advice)).toHaveLength(names.length === 2 ? 1 : 0)
})

test('the button is there only when the API allows it', async () => {
  await open({ ...FAILED, can_change_scans: false })
  expect(screen.queryByRole('button', { name: 'Change scans' })).toBeNull()
})

test.each([
  [true, 'Choose Change scans, then add all four again.'],
  [false, 'Create a new case and add all four again.'],
])('scans that can’t be used: can change them is %s', async (canChange, words) => {
  await open({ ...UNUSABLE, can_change_scans: canChange })
  expect(screen.getByText(words)).toBeTruthy()
})

test('while it waits, a second press does nothing and the focus stays', async () => {
  const changing = replyLater()
  const { api } = await open(FAILED, () => changing.promise)
  await userEvent.click(changeButton())

  const waiting = screen.getByRole('button', { name: 'Changing…' })
  expect(waiting.getAttribute('aria-disabled')).toBe('true')
  expect(document.activeElement).toBe(waiting)
  await userEvent.click(waiting)
  expect(api.mock.calls.filter(([path]) => path === ADDRESS)).toHaveLength(1)
})

test.each([
  [503, 'storage_unavailable', 'We couldn’t make this case a draft again. Please try again.'],
  [500, 'unexpected_error', 'Something went wrong on our side. Please try again.'],
])('%d %s is said beside the button, which works again', async (status, code, message) => {
  const { api } = await open(FAILED, () => refuse(status, code, message), FAILED)
  await userEvent.click(changeButton())

  const words = await screen.findByText(message)
  // This part of the page is read aloud when it changes.
  expect(words.closest('[aria-live="polite"]')).toBeTruthy()
  expect(document.activeElement).toBe(changeButton())
  api.mockImplementation(() => reply(200, READY_CASE))
  await userEvent.click(changeButton())
  expect(startButton()).toBeTruthy()
})

test('after a lost reply, pressing it again shows the draft', async () => {
  const { api } = await open(FAILED, rejectAsOffline, FAILED)
  await userEvent.click(changeButton())
  expect(
    await screen.findByText('We couldn’t reach BrainSeg. Check your connection, then try again.'),
  ).toBeTruthy()

  api.mockImplementation(() => reply(200, READY_CASE))
  await userEvent.click(changeButton())
  expect(document.activeElement).toBe(scanList())
})

const DONE: Case = {
  ...WAITING_CASE,
  status: 'done',
  analysis: { ...analysisWith('done', 'done', 'skipped', 'done'), result: 'no_tumor_detected' },
}
test.each([
  [
    'case_is_analyzing',
    'This case is being analyzed. Cancel the analysis first, then change its scans.',
    WAITING_CASE,
    'Waiting to start',
  ],
  [
    'case_has_result',
    'This case already has a result. Create a new case to use different scans.',
    DONE,
    'No tumor region detected',
  ],
])('%s: the page says why, and shows the case as it is now', async (code, message, now, title) => {
  await open(FAILED, () => refuse(409, code, message), now)
  await userEvent.click(changeButton())

  const heading = await screen.findByRole('heading', { level: 2, name: title })
  expect(screen.getByRole('alert').textContent).toBe(message)
  expect(screen.queryByRole('button', { name: /Chang/ })).toBeNull()
  // The button that was pressed has gone, so this keeps someone's place on the page.
  expect(document.activeElement).toBe(heading)
})

test('a refusal goes once the case has moved on', async () => {
  const message = 'This case is being analyzed. Cancel the analysis first.'
  const refused = () => refuse(409, 'case_is_analyzing', message)
  const { api } = await open(FAILED, refused, WAITING_CASE)
  await userEvent.click(changeButton())
  expect((await screen.findByRole('alert')).textContent).toBe(message)

  api.mockImplementation(() => reply(200, DONE))
  await screen.findByRole('heading', { name: 'No tumor region detected' }, { timeout: 4000 })
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a case deleted in another tab says so', async () => {
  const gone = 'We couldn’t find this case. It may have been deleted.'
  const { api } = await open(FAILED)
  api.mockImplementation(() => refuse(404, 'case_not_found', gone))
  await userEvent.click(changeButton())

  expect((await screen.findByRole('alert')).textContent).toContain(gone)
  expect(screen.getByRole('link', { name: 'Go to Cases' })).toBeTruthy()
})

test('cancelling still moves the focus after the scans were changed once', async () => {
  letDialogsOpen()
  const { api } = await open(FAILED)
  await userEvent.click(changeButton())
  const press = async (name: string, answer: Case) => {
    api.mockImplementation(() => reply(200, answer))
    const buttons = await screen.findAllByRole('button', { name })
    await userEvent.click(buttons.at(-1) ?? document.body)
  }
  await press('Start analysis', WAITING_CASE)
  await press('Cancel analysis', WAITING_CASE)
  await press('Cancel analysis', CANCELLED)

  expect(document.activeElement).toBe(
    await screen.findByRole('heading', { level: 2, name: 'You cancelled this analysis' }),
  )
})

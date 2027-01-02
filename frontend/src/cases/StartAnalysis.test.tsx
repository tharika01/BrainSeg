import { act, cleanup, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test } from 'vitest'
import type { Case } from '../api/types.ts'
import {
  READY_CASE,
  refuse,
  rejectAsOffline,
  reply,
  replyLater,
  WAITING_CASE,
} from './testing/fakeApi.ts'
import { renderCasePage } from './testing/renderCase.ts'

const startButton = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Start analysis' })
const ADDRESS = `/api/cases/${READY_CASE.id}/analyze`

afterEach(cleanup)

/** Open a ready draft. Pressing Start gets `started`, and asking for the case gets `later`. */
async function openReady(started: () => Promise<Response>, later: Case = READY_CASE) {
  const page = await renderCasePage(READY_CASE)
  page.api.mockImplementation((_, options) =>
    options?.method === 'POST' ? started() : reply(200, later),
  )
  return page
}

test('pressing Start opens the waiting page, and a second press does nothing', async () => {
  const starting = replyLater()
  const { api } = await openReady(() => starting.promise, WAITING_CASE)
  expect(startButton().disabled).toBe(false)
  expect(screen.queryByText(/available yet/)).toBeNull()

  await userEvent.click(startButton())
  const waiting = screen.getByRole('button', { name: 'Starting…' })
  expect(waiting.getAttribute('aria-disabled')).toBe('true')
  await userEvent.click(waiting)
  expect(api.mock.calls.filter(([path]) => path === ADDRESS)).toEqual([
    [ADDRESS, { method: 'POST' }],
  ])

  await act(async () => starting.answer(await reply(202, WAITING_CASE)))
  const heading = screen.getByRole('heading', { level: 2, name: 'Waiting to start' })
  // The button that was pressed has gone, so this keeps someone's place on the page.
  expect(document.activeElement).toBe(heading)
  expect(screen.queryByRole('list', { name: 'Scans' })).toBeNull()
})

test.each([
  ['analysis_not_available', 'Analysis isn’t available yet, because no models are in use.'],
  ['storage_unavailable', 'We couldn’t start the analysis. Please try again.'],
])('%s is said above the scans, and Start can be pressed again', async (code, message) => {
  await openReady(() => refuse(503, code, message))
  await userEvent.click(startButton())

  const note = await screen.findByRole('alert')
  expect(note.textContent).toBe(message)
  const rows = screen.getByRole('list', { name: 'Scans' })
  expect(note.compareDocumentPosition(rows)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  expect(startButton().getAttribute('aria-disabled')).toBe('false')
  expect(screen.getByRole('button', { name: 'Delete' })).toBeTruthy()
})

test('after a lost reply, pressing Start again shows the analysis that began', async () => {
  const { api } = await openReady(rejectAsOffline, WAITING_CASE)
  await userEvent.click(startButton())
  expect((await screen.findByRole('alert')).textContent).toBe(
    'We couldn’t reach BrainSeg. Check your connection, then try again.',
  )

  api.mockImplementation(() => reply(200, WAITING_CASE))
  await userEvent.click(startButton())

  expect(await screen.findByRole('heading', { name: 'Waiting to start' })).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a scan removed in another tab shows what to fix, until it is fixed', async () => {
  const withoutT2: Case = {
    ...READY_CASE,
    scans: READY_CASE.scans.filter((scan) => scan.scan_type !== 't2'),
    missing_scans: ['t2'],
  }
  const message = 'Add all four scans before you start.'
  const { api, uploads } = await openReady(() => refuse(409, 'scans_missing', message), withoutT2)
  await userEvent.click(startButton())

  expect(await screen.findByText('Still needed: T2')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toBe(message)
  expect(startButton().disabled).toBe(true)

  api.mockImplementation(() => reply(200, READY_CASE))
  await userEvent.upload(screen.getByLabelText('T2 file'), new File(['made up'], 'scan.nii.gz'))
  act(() => uploads.at(-1)?.answer(200, READY_CASE.scans[2]))
  await waitFor(() => expect(startButton().disabled).toBe(false))
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a case deleted in another tab says so', async () => {
  const gone = 'We couldn’t find this case. It may have been deleted.'
  const { api } = await openReady(() => refuse(404, 'case_not_found', gone))
  api.mockImplementation(() => refuse(404, 'case_not_found', gone))
  await userEvent.click(startButton())

  expect((await screen.findByRole('alert')).textContent).toContain(gone)
  expect(screen.getByRole('link', { name: 'Go to Cases' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Start analysis' })).toBeNull()
})

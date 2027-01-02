import { act, cleanup, fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import {
  BLANK_CASE,
  caseWith,
  type FakeUpload,
  refuse,
  reply,
  replyLater,
  scanOf,
} from './testing/fakeApi.ts'
import { choose, FILE, renderCasePage, rowOf } from './testing/renderCase.ts'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('a row shows real progress, then the check, then the scan', async () => {
  const { api, uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  const row = rowOf('T1')

  expect(row.getByText('Uploading, 0%')).toBeTruthy()
  act(() => upload.sent(629))
  expect(row.getByText('Uploading, 62%')).toBeTruthy()
  expect(row.getByRole<HTMLProgressElement>('progressbar', { name: 'T1 upload' }).value).toBe(62)
  act(() => upload.sent(1000))
  expect(row.getByText('Checking your scan')).toBeTruthy()
  expect(rowOf('T2').getByText('Not added yet')).toBeTruthy()

  api.mockImplementation(() => reply(200, caseWith('t1')))
  act(() => upload.answer(200, scanOf('t1')))

  expect(await row.findByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
  expect(row.getByRole('img', { name: 'Middle of the T1 scan' }).getAttribute('src')).toBe(
    scanOf('t1').preview_url,
  )
  expect(row.queryByRole('button', { name: 'Choose file for T1' })).toBeNull()
  expect(screen.getByText('Still needed: T1 with contrast, T2, FLAIR')).toBeTruthy()
})

test('only the contents of the file are sent, never its name', async () => {
  const { uploads } = await renderCasePage()
  const upload = await choose('T1 with contrast', uploads)

  expect(upload.address).toBe(`PUT /api/cases/${BLANK_CASE.id}/scans/t1_contrast`)
  expect(upload.body).toBe(FILE)
  expect(upload.headers).toEqual({ 'Content-Type': 'application/octet-stream' })
  expect(document.body.textContent).not.toContain('Jane')
})

test('a refused file says why, and another can be chosen', async () => {
  const { uploads } = await renderCasePage()
  const upload = await choose('T2', uploads)
  act(() => upload.answer(422, { code: 'blank', message: 'This scan is blank.' }))

  const alert = await rowOf('T2').findByRole('alert')
  expect(alert.textContent).toBe('This scan is blank.')

  await choose('T2', uploads)
  expect(rowOf('T2').queryByRole('alert')).toBeNull()
  expect(rowOf('T2').getByText('Uploading, 0%')).toBeTruthy()
})

test.each([
  ['a lost connection', (upload: FakeUpload) => upload.loseConnection()],
  ['a reply that isn’t ours', (upload: FakeUpload) => upload.answer(502, '<html>Bad Gateway')],
])('%s says the upload didn’t finish', async (_, fail) => {
  const { uploads } = await renderCasePage()
  const upload = await choose('FLAIR', uploads)
  act(() => fail(upload))

  const alert = await rowOf('FLAIR').findByRole('alert')
  expect(alert.textContent).toBe('The upload didn’t finish. Check your connection, then try again.')
  expect(rowOf('FLAIR').getByRole('button', { name: 'Choose file for FLAIR' })).toBeTruthy()
})

test('a file over the limit is refused without being sent', async () => {
  const { uploads } = await renderCasePage()
  const huge = new File([], 'huge.nii')
  Object.defineProperty(huge, 'size', { value: 50_000_001 })
  await userEvent.upload(screen.getByLabelText('T1 file'), huge)

  expect((await rowOf('T1').findByRole('alert')).textContent).toBe(
    'This file is too large. The limit is 50 MB, or 500 MB unpacked.',
  )
  expect(uploads).toHaveLength(0)
})

test('rows that finish together never fall back to empty while the page catches up', async () => {
  const { api, uploads } = await renderCasePage()
  const first = await choose('T1', uploads)
  const second = await choose('T2', uploads)
  const [older, newer] = [replyLater(), replyLater()]
  api.mockReturnValueOnce(older.promise).mockReturnValueOnce(newer.promise)

  await act(async () => first.answer(200, scanOf('t1')))
  await act(async () => second.answer(200, scanOf('t2')))
  // The older answer was asked for before T2 was in, so it must not count.
  await act(async () => older.answer(await reply(200, caseWith('t1'))))
  expect(rowOf('T1').queryByText('Not added yet')).toBeNull()
  expect(rowOf('T2').queryByText('Not added yet')).toBeNull()

  await act(async () => newer.answer(await reply(200, caseWith('t1', 't2'))))
  expect(rowOf('T1').getByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
  expect(rowOf('T2').getByText('case-7f3a9c_t2.nii.gz')).toBeTruthy()
})

test('with all four in, Start analysis is still off and says why', async () => {
  await renderCasePage(caseWith('t1', 't1_contrast', 't2', 'flair'))

  const start = screen.getByRole<HTMLButtonElement>('button', { name: 'Start analysis' })
  expect(start.disabled).toBe(true)
  expect(screen.getByText('Analysis isn’t available yet')).toBeTruthy()
})

test('a picture that can’t be loaded leaves the row without one', async () => {
  await renderCasePage(caseWith('t1'))

  fireEvent.error(screen.getByRole('img'))

  expect(screen.queryByRole('img')).toBeNull()
  expect(rowOf('T1').getByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
})

test('a case that stopped being a draft during the upload says why', async () => {
  const { api, uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  api.mockImplementation(() => reply(200, { ...BLANK_CASE, status: 'analyzing' }))
  const message = 'This case is already being analyzed, so its scans can’t change.'
  act(() => upload.answer(409, { code: 'not_a_draft', message }))

  expect(await screen.findByText('Analyzing')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toBe(message)
  expect(screen.queryByRole('list', { name: 'Scans' })).toBeNull()
})

test('the reason for the whole case stays when another row fails for its own reason', async () => {
  const { api, uploads } = await renderCasePage()
  const first = await choose('T1', uploads)
  const second = await choose('T2', uploads)
  api.mockImplementation(() => refuse(503, 'storage_unavailable', 'We couldn’t open this case.'))
  const message = 'This case is already being analyzed, so its scans can’t change.'
  await act(async () => first.answer(409, { code: 'not_a_draft', message }))
  api.mockImplementation(() => reply(200, BLANK_CASE))
  await act(async () => second.answer(422, { code: 'blank', message: 'This scan is blank.' }))

  expect(screen.getAllByText(message)).toHaveLength(1)
  expect(rowOf('T2').getByText('This scan is blank.')).toBeTruthy()
})

test('a case deleted during the upload leads back to Cases', async () => {
  const { api, uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  const message = 'We couldn’t find this case. It may have been deleted.'
  api.mockImplementation(() => refuse(404, 'case_not_found', message))
  act(() => upload.answer(404, { code: 'case_not_found', message }))

  expect(await screen.findByRole('link', { name: 'Go to Cases' })).toBeTruthy()
  expect(screen.getAllByRole('alert')).toHaveLength(1)
  expect(screen.queryByRole('list', { name: 'Scans' })).toBeNull()
})

import { act, cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { caseWith, type FakeUpload, reply, scanOf } from './testing/fakeApi.ts'
import { choose, renderCasePage, rowOf, showCasePage } from './testing/renderCase.ts'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

/** Whether the browser would ask before closing or reloading the page now. */
function asksBeforeLeaving() {
  const leaving = new Event('beforeunload', { cancelable: true })
  window.dispatchEvent(leaving)
  return leaving.defaultPrevented
}

const heard = () => rowOf('T1').getByRole('status').textContent

test.each<[string, (upload: FakeUpload) => void]>([
  ['is saved', (upload) => upload.answer(200, scanOf('t1'))],
  ['is refused', (upload) => upload.answer(422, { code: 'blank', message: 'Blank.' })],
  ['loses its connection', (upload) => upload.loseConnection()],
  ['is stopped', (upload) => upload.abort()],
])('the browser asks before leaving until the upload %s', async (_, end) => {
  const { uploads } = await renderCasePage()
  expect(asksBeforeLeaving()).toBe(false)

  const upload = await choose('T1', uploads)
  expect(asksBeforeLeaving()).toBe(true)
  act(() => upload.sent(1000))
  expect(asksBeforeLeaving()).toBe(true)

  await act(async () => end(upload))
  expect(asksBeforeLeaving()).toBe(false)
})

test('it still asks while another file is uploading', async () => {
  const { uploads } = await renderCasePage()
  const first = await choose('T1', uploads)
  const second = await choose('T2', uploads)

  await act(async () => first.answer(200, scanOf('t1')))
  expect(asksBeforeLeaving()).toBe(true)
  await act(async () => second.answer(200, scanOf('t2')))
  expect(asksBeforeLeaving()).toBe(false)
})

test('it still asks after going to another page inside BrainSeg', async () => {
  const { uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  cleanup()

  expect(asksBeforeLeaving()).toBe(true)
  await act(async () => upload.answer(200, scanOf('t1')))
  expect(asksBeforeLeaving()).toBe(false)
})

test('a screen reader hears each change to a row', async () => {
  const { api, uploads } = await renderCasePage()
  expect(heard()).toBe('')

  const first = await choose('T1', uploads)
  await userEvent.click(screen.getByRole('button', { name: 'Stop the T1 upload' }))
  await vi.waitFor(() => expect(heard()).toBe('T1 upload stopped'))
  expect(first.body).toBeTruthy()

  const second = await choose('T1', uploads)
  act(() => second.sent(1000))
  expect(heard()).toBe('Checking T1')
  api.mockImplementation(() => reply(200, caseWith('t1')))
  act(() => second.answer(200, scanOf('t1')))
  await vi.waitFor(() => expect(heard()).toBe('T1 added'))

  api.mockImplementation((_, options) =>
    options?.method === 'DELETE' ? reply(204, null) : reply(200, caseWith()),
  )
  await userEvent.click(screen.getByRole('button', { name: 'Remove T1' }))
  await vi.waitFor(() => expect(heard()).toBe('T1 removed'))
})

/** Leave the case, then open it again with an upload still running. */
async function comeBack() {
  cleanup()
  showCasePage()
  await screen.findByRole('list', { name: 'Scans' })
}

test('someone who comes back finds the upload still running, and then the scan', async () => {
  const { api, uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  act(() => upload.sent(300))
  await comeBack()

  expect(rowOf('T1').getByText('Uploading, 30%')).toBeTruthy()
  act(() => upload.sent(700))
  expect(rowOf('T1').getByText('Uploading, 70%')).toBeTruthy()
  api.mockImplementation(() => reply(200, caseWith('t1')))
  await act(async () => upload.answer(200, scanOf('t1')))
  expect(rowOf('T1').getByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
})

test('a refusal someone has seen is not shown again when they come back', async () => {
  const { uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  await act(async () => upload.answer(422, { code: 'blank', message: 'This scan is blank.' }))
  expect(rowOf('T1').getByText('This scan is blank.')).toBeTruthy()

  await comeBack()
  // Time for a remembered refusal to arrive, if there were one.
  await act(async () => new Promise((resolve) => setTimeout(resolve, 20)))
  expect(rowOf('T1').getByText('Not added yet')).toBeTruthy()
  expect(rowOf('T1').queryByText('This scan is blank.')).toBeNull()
})

test('an upload left running can still be stopped', async () => {
  const { uploads } = await renderCasePage()
  await choose('T1', uploads)
  await comeBack()

  await userEvent.click(screen.getByRole('button', { name: 'Stop the T1 upload' }))
  expect(await screen.findByRole('button', { name: 'Choose file for T1' })).toBeTruthy()
  expect(asksBeforeLeaving()).toBe(false)
})

test('a file refused while someone was away still says why', async () => {
  const { uploads } = await renderCasePage()
  const upload = await choose('T1', uploads)
  cleanup()
  await act(async () => upload.answer(422, { code: 'blank', message: 'This scan is blank.' }))

  await comeBack()
  expect((await rowOf('T1').findByRole('alert')).textContent).toBe('This scan is blank.')
})

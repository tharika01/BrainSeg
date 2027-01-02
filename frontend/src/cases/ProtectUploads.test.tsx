import { act, cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { caseWith, type FakeUpload, reply, scanOf } from './fakes.ts'
import { choose, openCase, rowOf } from './scanRows.ts'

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
  const { uploads } = await openCase()
  expect(asksBeforeLeaving()).toBe(false)

  const upload = await choose('T1', uploads)
  expect(asksBeforeLeaving()).toBe(true)
  act(() => upload.sent(1000))
  expect(asksBeforeLeaving()).toBe(true)

  await act(async () => end(upload))
  expect(asksBeforeLeaving()).toBe(false)
})

test('it still asks while another file is uploading', async () => {
  const { uploads } = await openCase()
  const first = await choose('T1', uploads)
  const second = await choose('T2', uploads)

  await act(async () => first.answer(200, scanOf('t1')))
  expect(asksBeforeLeaving()).toBe(true)
  await act(async () => second.answer(200, scanOf('t2')))
  expect(asksBeforeLeaving()).toBe(false)
})

test('it still asks after going to another page inside BrainSeg', async () => {
  const { uploads } = await openCase()
  const upload = await choose('T1', uploads)
  cleanup()

  expect(asksBeforeLeaving()).toBe(true)
  await act(async () => upload.answer(200, scanOf('t1')))
  expect(asksBeforeLeaving()).toBe(false)
})

test('a screen reader hears each change to a row', async () => {
  const { api, uploads } = await openCase()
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

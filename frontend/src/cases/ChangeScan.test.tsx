import { act, cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import type { Case } from '../api/types.ts'
import { BLANK_CASE, caseWith, refuse, reply, replyLater, scanOf } from './fakes.ts'
import { choose, openCase, rowOf } from './scanRows.ts'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const STILL_HERE = 'Your earlier scan is still here.'
const REPLACED: Case = { ...caseWith('t1'), scans: [scanOf('t1', 'second')] }
const button = (name: string) => screen.getByRole('button', { name })

test('a replacement shows its own picture', async () => {
  const { api, uploads } = await openCase(caseWith('t1'))
  const upload = await choose('T1', uploads)
  api.mockImplementation(() => reply(200, REPLACED))
  act(() => upload.answer(200, scanOf('t1', 'second')))

  const picture = await screen.findByRole('img', { name: 'Middle of the T1 scan' })
  expect(picture.getAttribute('src')).toBe(scanOf('t1', 'second').preview_url)
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a refused replacement keeps the earlier scan and says so', async () => {
  const { uploads } = await openCase(caseWith('t1'))
  const upload = await choose('T1', uploads)
  act(() => upload.answer(422, { code: 'blank', message: 'This scan is blank.' }))

  expect((await rowOf('T1').findByRole('alert')).textContent).toBe(
    `This scan is blank. ${STILL_HERE}`,
  )
  expect(rowOf('T1').getByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
  expect(button('Replace T1')).toBeTruthy()
})

test('when only the reply was lost, the row shows the new scan and no problem', async () => {
  const { api, uploads } = await openCase(caseWith('t1'))
  const upload = await choose('T1', uploads)
  api.mockImplementation(() => reply(200, REPLACED))
  act(() => upload.loseConnection())

  const picture = await screen.findByRole('img', { name: 'Middle of the T1 scan' })
  expect(picture.getAttribute('src')).toBe(scanOf('t1', 'second').preview_url)
  expect(screen.queryByRole('alert')).toBeNull()
})

test.each([
  ['an empty row', BLANK_CASE, 'Choose file for T1'],
  ['a filled row', caseWith('t1'), 'Replace T1'],
])('Stop leaves %s as it was', async (_, before, after) => {
  const { uploads } = await openCase(before)
  const upload = await choose('T1', uploads)
  act(() => upload.sent(300))

  await userEvent.click(button('Stop the T1 upload'))

  expect(await screen.findByRole('button', { name: after })).toBeTruthy()
  expect(rowOf('T1').queryByText(/Uploading/u)).toBeNull()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('Remove empties the row at once, and a keyboard keeps its place', async () => {
  const { api } = await openCase(caseWith('t1', 't2'))
  api.mockImplementation((_, options) =>
    options?.method === 'DELETE' ? reply(204, null) : reply(200, caseWith('t2')),
  )
  await userEvent.click(button('Remove T1'))

  expect(await rowOf('T1').findByText('Not added yet')).toBeTruthy()
  expect(api).toHaveBeenCalledWith(`/api/cases/${BLANK_CASE.id}/scans/t1`, { method: 'DELETE' })
  expect(rowOf('T1').queryByRole('img')).toBeNull()
  expect(rowOf('T2').getByText('case-7f3a9c_t2.nii.gz')).toBeTruthy()
  expect(document.activeElement).toBe(button('Choose file for T1'))
})

test('Remove can’t be pressed twice while it works', async () => {
  const { api } = await openCase(caseWith('t1'))
  const { promise } = replyLater()
  api.mockReturnValue(promise)
  await userEvent.click(button('Remove T1'))

  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Remove T1' }).disabled).toBe(true)
})

test('a scan that couldn’t be removed stays, with the reason', async () => {
  const { api } = await openCase(caseWith('t1'))
  const message = 'We couldn’t remove this scan. Please try again.'
  api.mockReturnValueOnce(refuse(503, 'storage_unavailable', message))
  await userEvent.click(button('Remove T1'))

  expect((await rowOf('T1').findByRole('alert')).textContent).toBe(message)
  expect(rowOf('T1').getByText('case-7f3a9c_t1.nii.gz')).toBeTruthy()
})

test('removing from a case that is no longer a draft says why', async () => {
  const { api } = await openCase(caseWith('t1'))
  const message = 'This case is already being analyzed, so its scans can’t change.'
  api.mockImplementation((_, options) =>
    options?.method === 'DELETE'
      ? refuse(409, 'not_a_draft', message)
      : reply(200, { ...caseWith('t1'), status: 'analyzing' }),
  )
  await userEvent.click(button('Remove T1'))

  expect(await screen.findByText('Analyzing')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toBe(message)
})

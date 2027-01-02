import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import type { Case } from '../api/types.ts'
import { BLANK_CASE, caseWith, fakeApi, refuse, reply, replyLater } from './testing/fakeApi.ts'
import { choose, renderCasePage, showCasePage } from './testing/renderCase.ts'

const OFFERED: Case = { ...BLANK_CASE, can_add_sample: true }
const ALL_FOUR = caseWith('t1', 't1_contrast', 't2', 'flair')
const withSample = (isSample: (index: number) => boolean, shown = ALL_FOUR): Case => ({
  ...shown,
  scans: shown.scans.map((scan, index) => ({ ...scan, is_sample: isSample(index) })),
})
const SAMPLE = withSample(() => true)

const button = () => screen.queryByRole('button', { name: 'Use the sample patient' })
const notice = () => screen.queryByText(/Our models learned from this patient/)
const press = () => userEvent.click(screen.getByRole('button', { name: 'Use the sample patient' }))
const instructions = () => screen.queryByText(/Add four scans of the same patient/)

test('offers the sample only when the API says it can be used', async () => {
  await renderCasePage(BLANK_CASE)
  expect(button()).toBeNull()
})

test('fills the four rows and says what the sample can’t show', async () => {
  const { api } = await renderCasePage(OFFERED)
  const adding = replyLater()
  api.mockImplementationOnce(() => adding.promise).mockImplementation(() => reply(200, SAMPLE))

  await press()
  expect(api).toHaveBeenLastCalledWith(`/api/cases/${OFFERED.id}/sample-scans`, { method: 'POST' })
  expect(screen.getByText('Adding the four scans…')).toBeTruthy()
  await press()
  expect(api).toHaveBeenCalledTimes(2)

  await act(async () => adding.answer(new Response(JSON.stringify(SAMPLE))))
  expect(screen.getAllByRole('button', { name: /^Replace/ })).toHaveLength(4)
  expect(button()).toBeNull()
  expect(instructions()).toBeNull()
  expect(document.activeElement).toBe(notice())
})

test('the notice stays while any sample scan does, without taking the focus', async () => {
  await renderCasePage(withSample((index) => index === 3))
  expect(notice()).not.toBeNull()
  expect(document.activeElement).toBe(document.body)
  expect(screen.getByRole('link', { name: 'UCSF-PDGM' })).toBeTruthy()
})

test('the instructions come back when a sample scan is removed', async () => {
  await renderCasePage(withSample(() => true, caseWith('t1', 't2')))
  expect(notice()).not.toBeNull()
  expect(instructions()).not.toBeNull()
})

test('someone’s own scans get no notice', async () => {
  await renderCasePage(ALL_FOUR)
  expect(notice()).toBeNull()
})

test('the notice also shows once the case is analyzed', async () => {
  fakeApi().mockImplementation(() => reply(200, { ...SAMPLE, status: 'done' }))
  showCasePage(SAMPLE.id)
  expect(await screen.findByText(/Our models learned from this patient/)).toBeTruthy()
})

test('a failure is explained beside the button, which can be pressed again', async () => {
  const { api } = await renderCasePage(OFFERED)
  const message = 'We couldn’t add the sample patient. Please try again.'
  api.mockImplementationOnce(() => refuse(503, 'storage_unavailable', message))
  await press()
  expect((await screen.findByRole('alert')).textContent).toBe(message)
  await press()
  expect(screen.queryByRole('alert')).toBeNull()
})

test.each([
  ['case_not_blank', 409, 'This case has already been used.'],
  ['sample_unavailable', 503, 'The sample patient isn’t available on this computer.'],
])('the reason stays when the button goes: %s', async (code, status, message) => {
  const { api } = await renderCasePage(OFFERED)
  api
    .mockImplementationOnce(() => refuse(status, code, message))
    .mockImplementation(() => reply(200, BLANK_CASE))
  await press()
  expect((await screen.findByRole('alert')).textContent).toBe(message)
  expect(button()).toBeNull()
})

test('a reason about the whole case is said once, even if the button is still there', async () => {
  const { api } = await renderCasePage(OFFERED)
  const message = 'The sample patient isn’t available on this computer.'
  api.mockImplementationOnce(() => refuse(503, 'sample_unavailable', message))
  await press()
  expect(await screen.findAllByText(message)).toHaveLength(1)
  expect(button()).not.toBeNull()
})

test('the sample clears the reason an earlier file was refused', async () => {
  const { api, uploads } = await renderCasePage(OFFERED)
  const upload = await choose('T1', uploads)
  await act(async () => upload.answer(422, { code: 'blank', message: 'This scan is blank.' }))
  expect(screen.getByText('This scan is blank.')).toBeTruthy()

  api.mockImplementation(() => reply(200, SAMPLE))
  await press()
  expect(await screen.findAllByRole('button', { name: /^Replace/ })).toHaveLength(4)
  expect(screen.queryByText('This scan is blank.')).toBeNull()
})

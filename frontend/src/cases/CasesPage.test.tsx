import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test } from 'vitest'
import { CasesPage } from './CasesPage.tsx'
import { BLANK_CASE, fakeApi, refuse, reply, replyLater } from './fakes.ts'

const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })

beforeEach(() => {
  window.location.hash = '#cases'
})
afterEach(cleanup)

test('New case opens the new case, and is off while it is made', async () => {
  const { promise, answer } = replyLater()
  const api = fakeApi().mockReturnValue(promise)
  render(<CasesPage />)

  await userEvent.click(button('New case'))
  expect(button('Creating…').disabled).toBe(true)
  expect(api.mock.calls).toEqual([['/api/cases', { method: 'POST' }]])

  answer(await reply(201, BLANK_CASE))
  await expect.poll(() => window.location.hash).toBe(`#cases/${BLANK_CASE.id}`)
})

test.each([
  [
    'the API’s own reason',
    () => refuse(503, 'storage_unavailable', 'We couldn’t create your case.'),
  ],
  ['no reply at all', () => Promise.reject(new TypeError('offline'))],
  ['a reply that isn’t ours', () => Promise.resolve(new Response('Bad gateway', { status: 502 }))],
])('after %s, Try again works', async (kind, failed) => {
  fakeApi().mockImplementationOnce(failed).mockReturnValue(reply(200, BLANK_CASE))
  render(<CasesPage />)

  await userEvent.click(button('New case'))
  const message = (await screen.findByRole('alert')).textContent
  expect(message).toContain(kind.startsWith('the API') ? 'create your case' : 'reach BrainSeg')
  expect(button('New case').disabled).toBe(false)

  await userEvent.click(button('Try again'))
  await expect.poll(() => window.location.hash).toBe(`#cases/${BLANK_CASE.id}`)
})

import { act, cleanup, screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test } from 'vitest'
import type { Case } from '../api/types.ts'
import { addressOfLatestList, rememberListPage } from '../route.ts'
import { CasePage } from './CasePage.tsx'
import { showCasePage } from './testing/renderCase.ts'
import { BLANK_CASE, fakeApi, refuse, reply, replyLater } from './testing/fakeApi.ts'

const open = () => showCasePage()
const arrow = () => screen.getByRole('link', { name: 'All cases' })

afterEach(() => {
  cleanup()
  rememberListPage(1)
})

test('a blank case shows four empty rows and why Start analysis is off', async () => {
  const api = fakeApi().mockReturnValue(reply(200, BLANK_CASE))
  open()

  expect(await screen.findByRole('heading', { level: 1, name: 'case-7f3a9c' })).toBeTruthy()
  expect(api.mock.calls[0]?.[0]).toBe(`/api/cases/${BLANK_CASE.id}`)
  const rows = within(screen.getByRole('list', { name: 'Scans' })).getAllByRole('listitem')
  expect(rows.map((row) => within(row).getByRole('heading').textContent)).toEqual([
    'T1',
    'T1 with contrast',
    'T2',
    'FLAIR',
  ])
  expect(screen.getAllByText('Not added yet')).toHaveLength(4)
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Start analysis' }).disabled).toBe(
    true,
  )
  expect(screen.getByText('Still needed: T1, T1 with contrast, T2, FLAIR')).toBeTruthy()
  await waitFor(() => expect(document.title).toBe('case-7f3a9c · BrainSeg'))
})

test('one arrow leads back to the page of the list someone came from', async () => {
  rememberListPage(3)
  fakeApi().mockReturnValue(reply(200, BLANK_CASE))
  open()

  const whileOpening = arrow()
  whileOpening.focus()
  expect(whileOpening.getAttribute('href')).toBe('#cases?page=3')
  await screen.findByRole('heading', { level: 1 })
  // The very same arrow, so someone on a keyboard keeps their place.
  expect(arrow()).toBe(whileOpening)
  expect(document.activeElement).toBe(whileOpening)
})

test('the arrow is there for a case that can’t be opened too', async () => {
  fakeApi().mockReturnValue(refuse(404, 'case_not_found', 'We couldn’t find this case.'))
  open()
  await screen.findByRole('alert')
  expect(arrow().getAttribute('href')).toBe(addressOfLatestList())
})

test('going to another case leaves nothing of the first behind', async () => {
  const other: Case = { ...BLANK_CASE, id: 'other', name: 'case-other', status: 'done' }
  const waiting = replyLater()
  fakeApi().mockReturnValueOnce(reply(200, BLANK_CASE)).mockReturnValueOnce(waiting.promise)
  const { rerender } = open()
  await screen.findByRole('heading', { level: 1, name: 'case-7f3a9c' })

  rerender(<CasePage caseId="other" />)
  expect(screen.queryByText('case-7f3a9c')).toBeNull()
  expect(screen.getByText('Opening the case…')).toBeTruthy()
  await act(async () => waiting.answer(await reply(200, other)))
  expect(screen.getByRole('heading', { level: 1, name: 'case-other' })).toBeTruthy()
})

test('a case that isn’t a draft says so and offers no rows to fill', async () => {
  const analyzing: Case = { ...BLANK_CASE, status: 'analyzing' }
  fakeApi().mockReturnValue(reply(200, analyzing))
  open()

  expect(await screen.findByText('Analyzing')).toBeTruthy()
  expect(screen.queryByText('Not added yet')).toBeNull()
})

test.each([
  ['case_not_found', 404],
  ['invalid_request', 422],
])('%s leads back to Cases', async (code, status) => {
  fakeApi().mockReturnValue(refuse(status, code, 'We couldn’t find this case.'))
  open()

  const alert = within(await screen.findByRole('alert'))
  expect(alert.getByText('We couldn’t find this case.')).toBeTruthy()
  expect(alert.getByRole('link', { name: 'Go to Cases' }).getAttribute('href')).toBe('#cases')
  expect(alert.queryByRole('button')).toBeNull()
})

test('a case that couldn’t be opened can be tried again', async () => {
  fakeApi()
    .mockReturnValueOnce(refuse(503, 'storage_unavailable', 'We couldn’t open this case.'))
    .mockReturnValue(reply(200, BLANK_CASE))
  open()

  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

  expect(await screen.findByText('case-7f3a9c')).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})

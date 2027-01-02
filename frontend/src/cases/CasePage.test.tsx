import { cleanup, render, screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test } from 'vitest'
import type { Case } from '../api/types.ts'
import { CasePage } from './CasePage.tsx'
import { BLANK_CASE, fakeApi, refuse, reply } from './fakes.ts'

const open = () => render(<CasePage caseId={BLANK_CASE.id} />)
const back = () => screen.getByRole('link', { name: 'All cases' }).getAttribute('href')
afterEach(cleanup)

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

test('one arrow leads back to every case, while the case opens and after', async () => {
  fakeApi().mockReturnValue(reply(200, BLANK_CASE))
  open()

  expect(back()).toBe('#cases')
  await screen.findByRole('heading', { level: 1 })
  expect(back()).toBe('#cases')
})

test('a case that isn’t a draft says so and offers no rows to fill', async () => {
  const analyzing: Case = { ...BLANK_CASE, status: 'analyzing' }
  fakeApi().mockReturnValue(reply(200, analyzing))
  open()

  expect(await screen.findByText('Analyzing')).toBeTruthy()
  expect(screen.queryByText('Not added yet')).toBeNull()
})

test.each(['case_not_found', 'invalid_request'])('%s leads back to Cases', async (code) => {
  fakeApi().mockReturnValue(refuse(404, code, 'We couldn’t find this case.'))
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

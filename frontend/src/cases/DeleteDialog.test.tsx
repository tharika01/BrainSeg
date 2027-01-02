import { act, cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test } from 'vitest'
import type { Case, CaseStatus } from '../api/types.ts'
import { rememberListPage } from '../route.ts'
import {
  BLANK_CASE,
  caseWith,
  fakeApi,
  letDialogsOpen,
  pressEscape,
  refuse,
  reply,
  replyLater,
} from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'

const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }))

async function openPage(shown: Case = BLANK_CASE) {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  showCasePage(shown.id)
  await screen.findByRole('button', { name: 'Delete' })
  return api
}

async function askToDelete(shown?: Case) {
  const api = await openPage(shown)
  await press('Delete')
  return api
}

beforeEach(letDialogsOpen)
afterEach(() => {
  cleanup()
  rememberListPage(1)
  window.location.hash = ''
})

test('it says what will be erased, and starts on the button that changes nothing', async () => {
  await askToDelete()

  expect(screen.getByRole('dialog', { name: 'Delete case-7f3a9c?' })).toBeTruthy()
  expect(
    screen.getByText('This erases the case, its scans and its results. It can’t be undone.'),
  ).toBeTruthy()
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Keep it' }))
})

test('Keep it sends nothing', async () => {
  const api = await askToDelete()
  await press('Keep it')

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('heading', { name: 'case-7f3a9c' })).toBeTruthy()
  expect(api.mock.calls).toHaveLength(1)
})

test('after deleting, it goes back to the page of the list someone came from', async () => {
  rememberListPage(3)
  const api = await askToDelete()
  api.mockImplementation(() => reply(204, null))
  await press('Delete case')

  await expect.poll(() => window.location.hash).toBe('#cases?page=3')
  expect(api).toHaveBeenLastCalledWith(`/api/cases/${BLANK_CASE.id}`, { method: 'DELETE' })
})

test('a case already deleted in another tab also goes back to the list', async () => {
  const api = await askToDelete()
  api.mockImplementation(() => refuse(404, 'case_not_found', 'We couldn’t find this case.'))
  await press('Delete case')

  await expect.poll(() => window.location.hash).toBe('#cases')
})

test('a case that couldn’t be deleted says why, and can be tried again', async () => {
  const api = await askToDelete()
  const message = 'We couldn’t delete this case. Please try again.'
  api.mockImplementation(() => refuse(503, 'storage_unavailable', message))
  await press('Delete case')

  expect(await screen.findByText(message)).toBeTruthy()
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Delete case' }).disabled).toBe(
    false,
  )
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Keep it' }))
})

test('while it is being deleted, nothing suggests it can still be kept', async () => {
  const api = await askToDelete()
  const deleting = replyLater()
  api.mockReturnValueOnce(deleting.promise)
  await press('Delete case')

  expect(button('Deleting…').disabled).toBe(true)
  expect(button('Keep it').disabled).toBe(true)
  expect(pressEscape(screen.getByRole('dialog'))).toBe(true)
  expect(screen.getByRole('dialog')).toBeTruthy()
})

test('someone who has gone to another page stays there when the case is gone', async () => {
  const api = await askToDelete()
  const deleting = replyLater()
  api.mockReturnValueOnce(deleting.promise)
  await press('Delete case')

  window.location.hash = '#cases/another'
  await act(async () => deleting.answer(await reply(204, null)))
  expect(window.location.hash).toBe('#cases/another')
})

test('an analysis started in another tab closes the question and says why', async () => {
  const api = await askToDelete(caseWith('t1'))
  const message = 'This case is being analyzed. Cancel the analysis first, then delete it.'
  api.mockImplementation((_, options) =>
    options?.method === 'DELETE'
      ? refuse(409, 'case_is_analyzing', message)
      : reply(200, { ...caseWith('t1'), status: 'analyzing' }),
  )
  await press('Delete case')

  expect(await screen.findByText('Analyzing')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toBe(message)
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('while a case is being analyzed, its page offers neither Rename nor Delete', async () => {
  fakeApi().mockImplementation(() => reply(200, { ...BLANK_CASE, status: 'analyzing' }))
  showCasePage()
  await screen.findByText('Analyzing')

  expect(screen.queryByRole('button', { name: 'Rename' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()
})

test.each<CaseStatus>(['draft', 'done', 'failed', 'cancelled'])(
  'a case that is %s can be deleted',
  async (status) => {
    await openPage({ ...BLANK_CASE, status })
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Delete' }).disabled).toBe(false)
  },
)

import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test } from 'vitest'
import { App } from '../App.tsx'
import type { CaseRow } from '../api/types.ts'
import { rememberListPage } from '../route.ts'
import {
  BLANK_CASE,
  fakeApi,
  letDialogsOpen,
  listOf,
  refuse,
  reply,
  replyLater,
  ROW,
} from './testing/fakeApi.ts'

const OTHER: CaseRow = { ...ROW, id: 'other', name: 'Class demo', status: 'done' }
const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }))
const names = () =>
  within(screen.getByRole('list', { name: 'Your cases' }))
    .getAllByRole('link')
    .map((link) => link.querySelector('.case-name')?.textContent)

/** Open the list with these rows. `server.rows` is what the API returns from then on. */
async function openList(rows: CaseRow[] = [ROW, OTHER]) {
  const server = { rows, change: () => reply(204, null) }
  const api = fakeApi().mockImplementation((_, options) =>
    options?.method ? server.change() : reply(200, listOf(server.rows)),
  )
  render(<App />)
  await screen.findByRole('list', { name: 'Your cases' })
  return { api, server }
}

beforeEach(() => {
  letDialogsOpen()
  window.scrollTo = () => undefined
  window.location.hash = '#cases'
})
afterEach(() => {
  cleanup()
  rememberListPage(1)
  window.location.hash = ''
})

test('a case is renamed from its row, without opening it', async () => {
  const { api, server } = await openList()
  await press('Rename Class demo')
  const box = screen.getByRole<HTMLInputElement>('textbox', { name: 'Case name' })
  expect(box.value).toBe('Class demo')

  server.rows = [ROW, { ...OTHER, name: 'Monday demo' }]
  server.change = () => reply(200, { ...BLANK_CASE, id: 'other', name: 'Monday demo' })
  await userEvent.clear(box)
  await userEvent.type(box, 'Monday demo{Enter}')

  await waitFor(() => expect(names()).toEqual(['case-7f3a9c', 'Monday demo']))
  expect(api).toHaveBeenCalledWith('/api/cases/other', {
    method: 'PATCH',
    body: '{"name":"Monday demo"}',
    headers: { 'Content-Type': 'application/json' },
  })
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(window.location.hash).toBe('#cases')
})

test('the new name shows at once, before the list has loaded again', async () => {
  const { api, server } = await openList()
  await press('Rename Class demo')
  server.change = () => {
    api.mockReturnValue(replyLater().promise)
    return reply(200, { ...BLANK_CASE, id: 'other', name: 'Monday demo' })
  }
  await press('Save name')

  await waitFor(() => expect(names()).toEqual(['case-7f3a9c', 'Monday demo']))
})

test('a case is deleted from its row after one question, and the list stays', async () => {
  const { api, server } = await openList()
  await press('Delete Class demo')
  expect(screen.getByRole('dialog', { name: 'Delete Class demo?' })).toBeTruthy()
  expect(api).toHaveBeenCalledTimes(1)

  server.rows = [ROW]
  await press('Delete case')

  await waitFor(() => expect(names()).toEqual(['case-7f3a9c']))
  expect(api).toHaveBeenCalledWith('/api/cases/other', { method: 'DELETE' })
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Cases' }))
  expect(window.location.hash).toBe('#cases')
})

test('Keep it changes nothing', async () => {
  const { api } = await openList()
  await press('Delete Class demo')
  await press('Keep it')

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(api).toHaveBeenCalledTimes(1)
})

test('the question stays until the deleted row is gone', async () => {
  const { api, server } = await openList()
  const list = replyLater()
  await press('Delete Class demo')
  server.change = () => {
    api.mockReturnValue(list.promise)
    return reply(204, null)
  }
  await press('Delete case')
  expect(button('Deleting…').disabled).toBe(true)

  await act(async () => list.answer(await reply(200, listOf([ROW]))))
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(names()).toEqual(['case-7f3a9c'])
})

test('deleting the last case leads back to how to start', async () => {
  const { server } = await openList([ROW])
  await press('Delete case-7f3a9c')
  server.rows = []
  await press('Delete case')

  expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeTruthy()
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})

test('a case being analyzed can be renamed but not deleted, and the button says why', async () => {
  await openList([{ ...OTHER, status: 'analyzing' }])

  expect(button('Rename Class demo').disabled).toBe(false)
  expect(button('Delete Class demo').disabled).toBe(true)
  expect(button('Delete Class demo').title).toBe('To delete this case, cancel the analysis first.')
})

test('an analysis started in another tab stops the delete, and the list says why', async () => {
  const { server } = await openList()
  const message = 'This case is being analyzed. Cancel the analysis first, then delete it.'
  await press('Delete Class demo')
  server.rows = [ROW, { ...OTHER, status: 'analyzing' }]
  server.change = () => refuse(409, 'case_is_analyzing', message)
  await press('Delete case')

  expect((await screen.findByRole('alert')).textContent).toBe(message)
  expect(screen.queryByRole('dialog')).toBeNull()
  await waitFor(() => expect(button('Delete Class demo').disabled).toBe(true))

  await press('Rename Class demo')
  expect(screen.queryByText(message)).toBeNull()
})

test.each([
  ['Rename Class demo', 'Save name'],
  ['Delete Class demo', 'Delete case'],
])('%s works out when the case was deleted in another tab', async (open, confirm) => {
  const { server } = await openList()
  await press(open)
  server.rows = [ROW]
  server.change = () => refuse(404, 'case_not_found', 'We couldn’t find this case.')
  await press(confirm)

  await waitFor(() => expect(names()).toEqual(['case-7f3a9c']))
  expect(screen.queryByRole('dialog')).toBeNull()
  // Someone deleting it got what they wanted, so only a rename has something to explain.
  expect(screen.queryByText('We couldn’t find this case.') !== null).toBe(open.startsWith('Rename'))
})

test('going to another page of the list while a delete runs leaves that page alone', async () => {
  const { api, server } = await openList()
  const deleting = replyLater()
  await press('Delete Class demo')
  server.change = () => deleting.promise
  await press('Delete case')

  server.rows = [{ ...ROW, name: 'From page 2' }]
  act(() => {
    window.location.hash = '#cases?page=2'
  })
  await waitFor(() => expect(names()).toEqual(['From page 2']))
  await act(async () => deleting.answer(await reply(204, null)))

  expect(names()).toEqual(['From page 2'])
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(api.mock.calls.some(([path]) => path === '/api/cases?page=2')).toBe(true)
})

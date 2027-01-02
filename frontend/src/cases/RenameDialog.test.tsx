import { act, cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test } from 'vitest'
import {
  BLANK_CASE,
  fakeApi,
  letDialogsOpen,
  pressEscape,
  refuse,
  reply,
  replyLater,
} from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'

const nameBox = () => screen.getByRole<HTMLInputElement>('textbox', { name: 'Case name' })
const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }))

async function openDialog() {
  const api = fakeApi().mockReturnValueOnce(reply(200, BLANK_CASE))
  showCasePage()
  await userEvent.click(await screen.findByRole('button', { name: 'Rename' }))
  return api
}

async function type(name: string) {
  await userEvent.clear(nameBox())
  await userEvent.type(nameBox(), name)
}

beforeEach(letDialogsOpen)
afterEach(cleanup)

test('a new name is sent, then shown', async () => {
  const api = await openDialog()
  expect(nameBox().value).toBe('case-7f3a9c')
  expect(screen.getByText(/don’t use a patient’s real name/)).toBeTruthy()

  const renamed = { ...BLANK_CASE, name: 'Class demo' }
  api.mockImplementation(() => reply(200, renamed))
  await type('Class demo{Enter}')

  expect(await screen.findByRole('heading', { name: 'Class demo' })).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
  const [path, options] = api.mock.calls[1] ?? []
  expect([path, options?.method, options?.body]).toEqual([
    `/api/cases/${BLANK_CASE.id}`,
    'PATCH',
    '{"name":"Class demo"}',
  ])
  expect(options?.headers).toEqual({ 'Content-Type': 'application/json' })
})

test('a refused name says why and keeps what was typed', async () => {
  const api = await openDialog()
  api.mockReturnValueOnce(refuse(422, 'name_too_long', 'This name is too long.'))
  await type('Far too long')
  await press('Save name')

  const dialog = within(screen.getByRole('dialog', { name: 'Rename this case' }))
  expect(await dialog.findByText('This name is too long.')).toBeTruthy()
  expect(nameBox().value).toBe('Far too long')
  expect(nameBox().getAttribute('aria-invalid')).toBe('true')
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Save name' }).disabled).toBe(false)
  expect(document.activeElement).toBe(nameBox())
})

test('Keep the old name sends nothing', async () => {
  const api = await openDialog()
  await type('Changed my mind')
  await press('Keep the old name')

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('heading', { name: 'case-7f3a9c' })).toBeTruthy()
  expect(api.mock.calls).toHaveLength(1)
})

test('Escape closes it without sending anything', async () => {
  const api = await openDialog()
  let isRefused = true
  act(() => {
    isRefused = pressEscape(screen.getByRole('dialog'))
  })
  expect(isRefused).toBe(false)
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(api.mock.calls).toHaveLength(1)
})

test('while the name is being saved, nothing suggests it can be taken back', async () => {
  const api = await openDialog()
  const saving = replyLater()
  api.mockReturnValueOnce(saving.promise)
  await press('Save name')

  expect(button('Saving…').disabled).toBe(true)
  expect(button('Keep the old name').disabled).toBe(true)
  expect(pressEscape(screen.getByRole('dialog'))).toBe(true)
  expect(screen.getByRole('dialog')).toBeTruthy()

  api.mockImplementation(() => reply(200, BLANK_CASE))
  await act(async () => saving.answer(await reply(200, BLANK_CASE)))
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('a problem that isn’t about the name doesn’t mark the name as wrong', async () => {
  const api = await openDialog()
  const message = 'We couldn’t save the new name. Please try again.'
  const again = replyLater()
  api
    .mockReturnValueOnce(refuse(503, 'storage_unavailable', message))
    .mockReturnValueOnce(again.promise)
  await press('Save name')
  expect(await screen.findByText(message)).toBeTruthy()
  expect(nameBox().getAttribute('aria-invalid')).toBe('false')

  // The old reason goes as soon as it is tried again.
  await press('Save name')
  expect(screen.queryByText(message)).toBeNull()
})

test('a case deleted in another tab closes the box and leads back to Cases', async () => {
  const api = await openDialog()
  api.mockImplementation(() => refuse(404, 'case_not_found', 'We couldn’t find this case.'))
  await press('Save name')

  expect(await screen.findByRole('link', { name: 'Go to Cases' })).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('after a rename the page asks once more, so the newest name has the last word', async () => {
  const newest = replyLater()
  const renamed = { ...BLANK_CASE, name: 'Class demo' }
  const api = await openDialog()
  api.mockReturnValueOnce(reply(200, renamed)).mockReturnValueOnce(newest.promise)
  await press('Save name')
  expect(await screen.findByRole('heading', { name: 'Class demo' })).toBeTruthy()

  await act(async () => newest.answer(await reply(200, { ...renamed, name: 'Newer still' })))
  expect(screen.getByRole('heading', { name: 'Newer still' })).toBeTruthy()
})

import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test } from 'vitest'
import { CasePage } from './CasePage.tsx'
import { BLANK_CASE, fakeApi, letDialogsOpen, refuse, reply } from './fakes.ts'

const nameBox = () => screen.getByRole<HTMLInputElement>('textbox', { name: 'Case name' })
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }))

async function openDialog() {
  const api = fakeApi().mockReturnValueOnce(reply(200, BLANK_CASE))
  render(<CasePage caseId={BLANK_CASE.id} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Rename' }))
  return api
}

async function type(name: string) {
  await userEvent.clear(nameBox())
  await userEvent.type(nameBox(), name)
}

beforeEach(letDialogsOpen)
afterEach(cleanup)

test('a new name is sent, then shown without asking for the case again', async () => {
  const api = await openDialog()
  expect(nameBox().value).toBe('case-7f3a9c')
  expect(screen.getByText(/don’t use a patient’s real name/)).toBeTruthy()

  api.mockReturnValueOnce(reply(200, { ...BLANK_CASE, name: 'Class demo' }))
  await type('Class demo{Enter}')

  expect(await screen.findByRole('heading', { name: 'Class demo' })).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(api.mock.calls).toHaveLength(2)
  const [path, options] = api.mock.lastCall ?? []
  expect([path, options?.method, options?.body]).toEqual([
    `/api/cases/${BLANK_CASE.id}`,
    'PATCH',
    '{"name":"Class demo"}',
  ])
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
})

test('Keep the old name sends nothing', async () => {
  const api = await openDialog()
  await type('Changed my mind')
  await press('Keep the old name')

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('heading', { name: 'case-7f3a9c' })).toBeTruthy()
  expect(api.mock.calls).toHaveLength(1)
})

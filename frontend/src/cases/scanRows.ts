import { createElement } from 'react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { Case } from '../api/types.ts'
import { CasePage } from './CasePage.tsx'
import { BLANK_CASE, fakeApi, fakeUploads, type FakeUpload, reply } from './fakes.ts'

/** A made-up file whose name must never leave the computer. */
export const FILE = new File(['made up'], 'Jane Q Patient.nii.gz')

/** Open a case's page with made-up replies. Only for tests. */
export async function openCase(shown: Case = BLANK_CASE) {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  const uploads = fakeUploads()
  render(createElement(CasePage, { caseId: shown.id }))
  await screen.findByRole('list', { name: 'Scans' })
  return { api, uploads }
}

/** Look inside one row. */
export function rowOf(name: string) {
  const row = screen.getByRole('heading', { level: 2, name }).closest('li')
  if (!row) {
    throw new Error(`There is no ${name} row`)
  }
  return within(row)
}

/** Choose a file for a row, and return the upload it starts. */
export async function choose(name: string, uploads: FakeUpload[], file = FILE) {
  await userEvent.upload(screen.getByLabelText(`${name} file`), file)
  const started = uploads.at(-1)
  if (!started) {
    throw new Error('No upload started')
  }
  return started
}

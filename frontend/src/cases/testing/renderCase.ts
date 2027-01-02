import { createElement } from 'react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { Case } from '../../api/types.ts'
import { CasePage } from '../CasePage.tsx'
import { BLANK_CASE, fakeApi, fakeUploads, type FakeUpload, reply } from './fakeApi.ts'

/** A made-up file whose name must never leave the computer. */
export const FILE = new File(['made up'], 'Jane Q Patient.nii.gz')

/** Put a case's page on the screen, with its address in the address bar. */
export function showCasePage(caseId = BLANK_CASE.id) {
  window.location.hash = `#cases/${caseId}`
  return render(createElement(CasePage, { caseId }))
}

/** Open a draft's page with made-up replies, and wait for its four rows. */
export async function renderCasePage(shown: Case = BLANK_CASE) {
  const api = fakeApi().mockImplementation(() => reply(200, shown))
  const uploads = fakeUploads()
  showCasePage(shown.id)
  await screen.findByRole('list', { name: 'Scans' })
  return { api, uploads }
}

/** What each step's row says, without what it shows once it is opened. */
export const stepRows = () =>
  Array.from(
    screen.getByRole('list', { name: 'Steps' }).children,
    (step) => (step.querySelector('summary') ?? step).textContent,
  )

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

import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { addressOfLatestList, rememberListPage } from '../route.ts'
import { CasesPage } from './CasesPage.tsx'
import { BLANK_CASE, fakeApi, listOf, refuse, reply, replyLater, ROW } from './testing/fakeApi.ts'

const TEN_ROWS = Array.from({ length: 10 }, (_, index) => ({ ...ROW, id: `case-${index}` }))
const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })

const open = (listPage = '1') => render(<CasesPage listPage={listPage} />)

beforeEach(() => {
  window.location.hash = '#cases'
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  rememberListPage(1)
})

test('New case opens the new case, and is off while it is made', async () => {
  const { promise, answer } = replyLater()
  const api = fakeApi()
    .mockReturnValueOnce(reply(200, listOf([])))
    .mockReturnValue(promise)
  open()

  await userEvent.click(button('New case'))
  expect(button('Creating…').disabled).toBe(true)
  expect(api).toHaveBeenLastCalledWith('/api/cases', expect.objectContaining({ method: 'POST' }))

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
  fakeApi()
    .mockReturnValueOnce(reply(200, listOf([])))
    .mockImplementationOnce(failed)
    .mockReturnValue(reply(200, BLANK_CASE))
  open()

  await userEvent.click(button('New case'))
  const message = (await screen.findByRole('alert')).textContent
  expect(message).toContain(kind.startsWith('the API') ? 'create your case' : 'reach BrainSeg')
  expect(button('New case').disabled).toBe(false)

  await userEvent.click(button('Try again'))
  await expect.poll(() => window.location.hash).toBe(`#cases/${BLANK_CASE.id}`)
})

test('someone with no cases is told how to start', async () => {
  fakeApi().mockReturnValue(reply(200, listOf([])))
  open()

  expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeTruthy()
  expect(screen.getByText(/add four MRI scans from the same visit/)).toBeTruthy()
})

test('each row names the case, says where it has got to, and opens it', async () => {
  const done = { ...ROW, id: 'done', name: 'Class demo', status: 'done' } as const
  const rows = [{ ...ROW, scan_count: 2 }, { ...done, result: 'uncertain' } as const]
  fakeApi().mockReturnValue(reply(200, listOf(rows)))
  open()

  const links = within(await screen.findByRole('list', { name: 'Your cases' })).getAllByRole('link')
  expect(links.map((link) => link.textContent)).toEqual([
    'case-7f3a9c2 of 4 scans addedDraft',
    'Class demoUncertainDone',
  ])
  expect(links[1]?.getAttribute('href')).toBe('#cases/done')
  expect(screen.queryByRole('navigation')).toBeNull()
})

test('page numbers appear once there is more than one page', async () => {
  const api = fakeApi().mockReturnValue(
    reply(200, listOf(TEN_ROWS, { page: 2, total_cases: 23, total_pages: 3 })),
  )
  open('2')

  const pages = within(await screen.findByRole('navigation', { name: 'Pages of cases' }))
  expect(api.mock.lastCall?.[0]).toBe('/api/cases?page=2')
  expect(screen.getByText('11 to 20 of 23 cases')).toBeTruthy()
  expect(pages.getByRole('link', { current: 'page' }).textContent).toBe('2')
  expect(pages.getByRole('link', { name: 'Previous page' }).getAttribute('href')).toBe('#cases')
  expect(pages.getByRole('link', { name: 'Next page' }).getAttribute('href')).toBe('#cases?page=3')
})

test('a page past the end goes to the last one', async () => {
  fakeApi().mockReturnValue(reply(200, listOf([], { page: 9, total_cases: 23, total_pages: 3 })))
  const before = window.history.length
  open('9')

  await expect.poll(() => window.location.hash).toBe('#cases?page=3')
  // Otherwise Back would lead to the missing page, which would send them straight here again.
  expect(window.history.length).toBe(before)
  expect(screen.queryByText('No cases yet')).toBeNull()
})

test('a list that couldn’t load can be tried again', async () => {
  fakeApi()
    .mockReturnValueOnce(refuse(503, 'storage_unavailable', 'We couldn’t load your cases.'))
    .mockReturnValue(reply(200, listOf([ROW])))
  open()

  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

  expect(await screen.findByText('case-7f3a9c')).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('someone who leaves while a case is made is not pulled into it', async () => {
  const { promise, answer } = replyLater()
  fakeApi()
    .mockReturnValueOnce(reply(200, listOf([])))
    .mockReturnValue(promise)
  const { unmount } = open()
  await userEvent.click(button('New case'))

  unmount()
  window.location.hash = '#overview'
  await act(async () => answer(await reply(201, BLANK_CASE)))

  expect(window.location.hash).toBe('#overview')
})

test('Try again says it is trying, and asks only once', async () => {
  const { promise, answer } = replyLater()
  const api = fakeApi()
    .mockReturnValueOnce(refuse(503, 'storage_unavailable', 'We couldn’t load your cases.'))
    .mockReturnValue(promise)
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

  await userEvent.click(button('Trying again…'))
  expect(api).toHaveBeenCalledTimes(2)

  await act(async () => answer(await refuse(503, 'storage_unavailable', 'Still not.')))
  expect(button('Try again')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toContain('Still not.')
})

test('the list remembers which page someone was on, once it has loaded', async () => {
  fakeApi().mockReturnValue(reply(200, listOf([ROW], { page: 2, total_cases: 11, total_pages: 2 })))
  open('2')
  await screen.findByText('case-7f3a9c')
  expect(addressOfLatestList()).toBe('#cases?page=2')
})

test('a page that isn’t a number says so and leads to the first', async () => {
  const api = fakeApi().mockReturnValue(
    refuse(422, 'invalid_request', 'This link doesn’t look right.'),
  )
  open('two&x=1')

  expect(await screen.findByText('This link doesn’t look right.')).toBeTruthy()
  expect(api.mock.lastCall?.[0]).toBe('/api/cases?page=two%26x%3D1')
  expect(screen.getByRole('link', { name: 'Go to Cases' }).getAttribute('href')).toBe('#cases')
})

test('a row shows its picture, or goes without when it can’t be loaded', async () => {
  const preview = '/api/cases/1/scans/t1/preview?v=1'
  fakeApi().mockReturnValue(reply(200, listOf([{ ...ROW, preview_url: preview }])))
  const { container } = open()
  await screen.findByText('case-7f3a9c')

  const picture = container.querySelector('img')
  expect(picture?.getAttribute('src')).toBe(preview)
  if (picture) {
    fireEvent.error(picture)
  }
  expect(container.querySelector('img')).toBeNull()
})

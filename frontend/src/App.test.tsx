import { act, cleanup, render, screen, within } from '@testing-library/react'
import { App } from './App.tsx'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

type Notify = (entries: { target: Element; isIntersecting: boolean }[]) => void
let sectionsMoved: Notify

function goTo(hash: string) {
  act(() => {
    window.location.hash = hash
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  })
}

const tab = (name: string) =>
  within(screen.getByRole('navigation', { name: 'Main' })).getByRole('link', { name })
const footer = () => screen.getByRole('contentinfo').textContent
const heading = (name: string) => screen.queryByRole('heading', { level: 1, name })
const HERO = 'From an MRI scan to an answer you can follow'
const scrollIntoView = vi.fn<() => void>()
const CASE_ID = '7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4'

beforeEach(() => {
  vi.clearAllMocks()
  window.location.hash = ''
  Element.prototype.scrollIntoView = scrollIntoView
  vi.stubGlobal('scrollTo', vi.fn<() => void>())
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  vi.stubGlobal('fetch', () => Promise.reject(new Error('offline')))
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      observe = vi.fn<() => void>()
      disconnect = vi.fn<() => void>()
      constructor(notify: Notify) {
        sectionsMoved = notify
      }
    },
  )
})
afterEach(cleanup)

test('opens on Overview, and the tabs switch pages', async () => {
  render(<App />)
  expect(heading(HERO)).toBeTruthy()
  expect(tab('Overview').getAttribute('aria-current')).toBe('page')
  expect(await screen.findByText(/sample scan couldn’t be loaded/)).toBeTruthy()

  goTo(tab('Cases').getAttribute('href') ?? '')
  expect(heading('Cases')).toBeTruthy()
  expect(heading(HERO)).toBeNull()
  expect(screen.getByRole('button', { name: 'New case' })).toBeTruthy()
  expect(tab('Cases').getAttribute('aria-current')).toBe('page')
  expect(document.title).toBe('Cases · BrainSeg')

  goTo(tab('Overview').getAttribute('href') ?? '')
  expect(heading(HERO)).toBeTruthy()
})

test('every page says it is not for medical use, and nothing else in the footer', async () => {
  render(<App />)
  await screen.findByText(/sample scan couldn’t be loaded/)
  expect(footer()).toBe('For learning and demonstration only. Not for medical use.')
  goTo('#cases')
  expect(footer()).toBe('For learning and demonstration only. Not for medical use.')
})

test('a link to a case opens it, under the Cases tab', async () => {
  window.location.hash = `#cases/${CASE_ID}`
  render(<App />)
  expect(await screen.findByText(/couldn’t reach BrainSeg/)).toBeTruthy()
  expect(tab('Cases').getAttribute('aria-current')).toBe('page')

  goTo('#cases')
  expect(heading('Cases')).toBeTruthy()
  // The link that was clicked is gone, so focus moves to the new page.
  expect(document.activeElement).toBe(screen.getByRole('main'))
})

test('a link to a section opens Overview at that section', async () => {
  window.location.hash = '#models'
  render(<App />)
  await screen.findByText(/sample scan couldn’t be loaded/)
  expect(scrollIntoView.mock.contexts).toEqual([document.getElementById('models')])
})

test('the page bar marks the section being read', async () => {
  render(<App />)
  await screen.findByText(/sample scan couldn’t be loaded/)
  const link = screen.getByRole('link', { name: 'The data' })
  const target = document.getElementById('data')
  if (!target) {
    throw new Error('no data section')
  }

  act(() => sectionsMoved([{ target, isIntersecting: true }]))
  expect(link.getAttribute('aria-current')).toBe('location')

  act(() => sectionsMoved([{ target, isIntersecting: false }]))
  expect(link.getAttribute('aria-current')).toBeNull()
})

test('final test counts are 20% per type and hospital', async () => {
  render(<App />)
  await screen.findByText(/sample scan couldn’t be loaded/)
  const cells = screen.getAllByRole('cell').map((cell) => cell.textContent)
  expect(cells).toEqual(['74', '73', '147', '17', '15', '32', '3', '13', '16'])
})

test('the page number in the address reaches the list', async () => {
  const api = vi.fn<(path: string) => Promise<Response>>(() => Promise.reject(new Error('offline')))
  vi.stubGlobal('fetch', api)
  window.location.hash = '#cases?page=2'
  render(<App />)
  expect(await screen.findByText(/couldn’t reach BrainSeg/)).toBeTruthy()
  expect(api.mock.lastCall?.[0]).toBe('/api/cases?page=2')
})

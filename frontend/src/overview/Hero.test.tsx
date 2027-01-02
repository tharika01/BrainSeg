import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { type BrainRenderer, startBrain } from '../brain3d/brainRenderer.ts'
import { tinyScan } from '../scan/tinyScan.ts'
import { Hero } from './Hero.tsx'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

vi.mock('../brain3d/brainRenderer.ts')

const brain = {
  show: vi.fn<BrainRenderer['show']>(),
  turn: vi.fn<BrainRenderer['turn']>(),
  stop: vi.fn<BrainRenderer['stop']>(),
}
const scan = tinyScan()

const step = (name: RegExp) => screen.getByRole('button', { name })
const theBrain = () => screen.getByRole('application')

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(startBrain).mockReturnValue(brain)
})
afterEach(cleanup)

test('starts on Find the tumor and explains the step that is picked', async () => {
  render(<Hero scan={scan} />)
  expect(step(/Find the tumor/).getAttribute('aria-pressed')).toBe('true')

  await userEvent.click(step(/Identify the type/))

  expect(step(/Find the tumor/).getAttribute('aria-pressed')).toBe('false')
  expect(screen.getByText(/compare it with known tumors/)).toBeTruthy()
  expect(brain.show).toHaveBeenLastCalledWith({ cut: 1, glass: 1, tumor: 1, zoom: 1.9 })
})

test('the slider cuts the brain, and picking a step puts it back', async () => {
  render(<Hero scan={scan} />)

  fireEvent.change(screen.getByRole('slider', { name: 'Slice through' }), {
    target: { value: '40' },
  })
  expect(brain.show).toHaveBeenLastCalledWith(expect.objectContaining({ cut: 0.4 }))

  await userEvent.click(step(/Read the scan/))
  expect(brain.show).toHaveBeenLastCalledWith(expect.objectContaining({ cut: 1 }))
})

test('arrow keys turn the brain', async () => {
  render(<Hero scan={scan} />)
  theBrain().focus()

  await userEvent.keyboard('{ArrowLeft}{ArrowDown}x')

  expect(brain.turn.mock.calls).toEqual([
    [0.15, 0],
    [0, 0.15],
  ])
})

test('credits the scan and says the outline is not the work of a model', () => {
  render(<Hero scan={scan} />)
  expect(screen.getByRole('link', { name: 'UCSF-PDGM' })).toBeTruthy()
  expect(screen.getByText(/isn’t the work of a BrainSeg model/)).toBeTruthy()
})

test('without the scan the steps still explain, but nothing is measured', async () => {
  render(<Hero scan="unavailable" />)
  expect(screen.getByText(/couldn’t be loaded/)).toBeTruthy()
  expect(screen.queryByText(/Drag the brain/)).toBeNull()

  await userEvent.click(step(/See it in 3D/))
  expect(screen.getByText('The outline becomes a shape we can measure.')).toBeTruthy()
})

test('says so when the browser can’t draw in 3D', () => {
  vi.mocked(startBrain).mockReturnValue(undefined)
  render(<Hero scan={scan} />)
  expect(screen.getByText(/can’t show the 3D brain/)).toBeTruthy()
  expect(screen.queryByRole('slider')).toBeNull()
  // The pictures below still show the scan, so its credit stays.
  expect(screen.getByRole('link', { name: 'UCSF-PDGM' })).toBeTruthy()
})

test('says so when the 3D graphics stop later', () => {
  render(<Hero scan={scan} />)
  fireEvent(theBrain(), new Event('webglcontextlost'))
  expect(screen.getByText(/can’t show the 3D brain/)).toBeTruthy()
  expect(brain.stop).toHaveBeenCalledOnce()
})

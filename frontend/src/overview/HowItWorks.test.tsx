import { cleanup, render, screen } from '@testing-library/react'
import { tinyScan } from '../scan/tinyScan.ts'
import { HowItWorks } from './HowItWorks.tsx'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

const putImageData = vi.fn<CanvasRenderingContext2D['putImageData']>()

beforeEach(() => {
  vi.clearAllMocks()
  vi.stubGlobal('ImageData', vi.fn<() => void>())
  // jsdom has no canvas drawing.
  Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
    configurable: true,
    value: () => ({ putImageData }),
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('draws the patient at each step, moving in on the tumor for the type', () => {
  render(<HowItWorks scan={{ ...tinyScan(), tumorCenter: [3, 3, 1] }} />)

  expect(screen.getAllByRole('img')).toHaveLength(6)
  const closeUp = screen.getByRole<HTMLCanvasElement>('img', { name: /Close-up/ })
  expect([closeUp.width, closeUp.height]).toEqual([2, 2])
  // Moved two points left and up, so the far corner, where this tumor is, stays in view.
  expect(putImageData).toHaveBeenCalledWith(expect.anything(), -2, -2)
})

test('labels the example answer as made up', () => {
  render(<HowItWorks scan={tinyScan()} />)
  expect(screen.getByText('Sample result')).toBeTruthy()
  expect(screen.getByText(/Not a model’s answer/)).toBeTruthy()
})

test('says the outline isn’t a model’s, and that the models don’t run here yet', () => {
  render(<HowItWorks scan={tinyScan()} />)
  expect(screen.getByText(/outline in this picture is the dataset’s, not the model’s/)).toBeTruthy()
  expect(screen.getByText(/can’t run them or explain their answers yet/)).toBeTruthy()
})

test('explains the steps without pictures when the scan is missing', () => {
  render(<HowItWorks scan="unavailable" />)
  expect(screen.getAllByText('No picture')).toHaveLength(4)
  expect(screen.getByRole('heading', { name: 'Outline the tumor' })).toBeTruthy()
})

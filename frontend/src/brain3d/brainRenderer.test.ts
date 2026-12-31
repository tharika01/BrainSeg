import { tinyScan } from '../scan/tinyScan.ts'
import { startBrain } from './brainRenderer.ts'
import { type BrainOnGpu, putBrainOnGpu } from './gpu.ts'
import type { BrainView } from './view.ts'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

vi.mock('./gpu.ts')

const WHOLE: BrainView = { cut: 1, glass: 0, tumor: 0, zoom: 1 }
const CLOSE: BrainView = { cut: 0.5, glass: 1, tumor: 1, zoom: 1.9 }

const gpu = {
  set: vi.fn<BrainOnGpu['set']>(),
  draw: vi.fn<BrainOnGpu['draw']>(),
  free: vi.fn<BrainOnGpu['free']>(),
}
const lastValue = (name: string) => gpu.set.mock.calls.findLast(([input]) => input === name)?.[1]

function visibleCanvas() {
  const canvas = document.createElement('canvas')
  Object.defineProperties(canvas, { clientWidth: { value: 300 }, clientHeight: { value: 200 } })
  return canvas
}

function start({ lessMotion = false } = {}) {
  vi.stubGlobal('matchMedia', () => ({ matches: lessMotion }))
  const brain = startBrain(visibleCanvas(), tinyScan(), WHOLE)
  if (!brain) {
    throw new Error('expected a brain')
  }
  return brain
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.clearAllMocks()
  vi.mocked(putBrainOnGpu).mockReturnValue(gpu)
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>()
      disconnect = vi.fn<() => void>()
    },
  )
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('a new view glides in, then drawing stops', () => {
  start().show(CLOSE)

  vi.advanceTimersToNextFrame()
  expect(lastValue('cut')).toBeCloseTo(0.94)

  vi.runAllTimers()
  expect(lastValue('cut')).toBe(CLOSE.cut)
  expect(lastValue('zoom')).toBe(CLOSE.zoom)
})

test('with reduced motion a new view appears at once', () => {
  start({ lessMotion: true }).show(CLOSE)
  vi.runAllTimers()
  expect(gpu.draw).toHaveBeenCalledTimes(1)
  expect(lastValue('cut')).toBe(CLOSE.cut)
})

test('the brain can’t be tipped right over', () => {
  start({ lessMotion: true }).turn(0, 99)
  vi.runAllTimers()
  expect(lastValue('turn')).toEqual([0.6, 1.5])
})

test('stopping frees the graphics chip and cancels the next frame', () => {
  const brain = start()
  brain.show(CLOSE)
  brain.stop()
  vi.runAllTimers()
  expect(gpu.free).toHaveBeenCalledOnce()
  expect(gpu.draw).not.toHaveBeenCalled()
})

test('without 3D graphics there is no brain', () => {
  vi.mocked(putBrainOnGpu).mockReturnValue(undefined)
  expect(startBrain(visibleCanvas(), tinyScan(), WHOLE)).toBeUndefined()
})

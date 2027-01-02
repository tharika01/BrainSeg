import { act, cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, onTestFinished, test, vi } from 'vitest'
import type { Case } from '../api/types.ts'
import type { HeadView } from '../viewer/headView.ts'
import { analysisWith, fakeApi, refuse, reply, WAITING_CASE } from './testing/fakeApi.ts'
import { showCasePage } from './testing/renderCase.ts'
import { pass } from './testing/time.ts'

// jsdom can't draw in 3D, so this stands in for the drawing. headView.test.ts checks the real one.
const { view, startHeadView } = vi.hoisted(() => {
  const made = {
    show: vi.fn<HeadView['show']>(),
    goTo: vi.fn<HeadView['goTo']>(),
    enlarge: vi.fn<HeadView['enlarge']>(),
    setStrength: vi.fn<HeadView['setStrength']>(),
    turn: vi.fn<HeadView['turn']>(),
    stop: vi.fn<HeadView['stop']>(),
  }
  return { view: made, startHeadView: vi.fn<(place: HTMLElement) => Promise<HeadView>>() }
})
vi.mock('../viewer/headView.ts', () => ({ startHeadView }))

// Only asked whether the browser can draw.
const getContext = vi.fn<() => unknown>()
Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', { value: getContext })

type Drawn = Awaited<ReturnType<HeadView['show']>>
const OUTLINE = '/outline-of-this-analysis'
const LOOKING: Case = {
  ...WAITING_CASE,
  analysis: analysisWith('done', 'running', 'waiting', 'waiting'),
}
const FOUND: Case = {
  ...WAITING_CASE,
  analysis: {
    ...analysisWith('done', 'done', 'running', 'waiting'),
    outline_url: OUTLINE,
    volume_ml: 42,
  },
}
const now: { shown: Case; broken: string[] } = { shown: LOOKING, broken: [] }
const isFile = (path: string) => path === OUTLINE || path.includes('/scans/')

const press = async (name: string) => {
  fireEvent.click(screen.getByRole('button', { name }))
  await pass(0)
}
const slice = () => screen.getByRole<HTMLInputElement>('slider', { name: 'Slice' })

/** Open the case, and return every file the page has asked for so far. */
async function open(shown: Case) {
  now.shown = shown
  const api = fakeApi().mockImplementation((path) => {
    if (now.broken.some((part) => path.includes(part))) {
      return refuse(404, 'not_found', 'Not for the screen')
    }
    return isFile(path) ? Promise.resolve(new Response(path)) : reply(200, now.shown)
  })
  const page = showCasePage(shown.id)
  await pass(0)
  return { page, files: () => api.mock.calls.map(([path]) => path).filter(isFile) }
}

beforeEach(() => {
  vi.useFakeTimers()
  now.broken = []
  getContext.mockReset().mockReturnValue({ getExtension: () => null })
  startHeadView.mockReset().mockResolvedValue(view)
  view.show
    .mockReset()
    .mockImplementation((_, outline) =>
      Promise.resolve({ hasOutline: Boolean(outline), widest: outline && [0.3, 0.6, 0.505] }),
    )
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.clearAllMocks()
})

test('T1 with contrast loads first, and another scan only when it is chosen', async () => {
  const { files } = await open(LOOKING)
  expect(files()).toEqual([expect.stringContaining('/scans/t1_contrast?v=')])
  expect(screen.getByText('Pictures of the T1 with contrast scan.')).toBeTruthy()
  const buttons = within(screen.getByRole('group', { name: 'Which scan to show' }))
  expect(buttons.getAllByRole('button').map((button) => button.textContent)).toEqual([
    'T1 with contrast',
    'T1',
    'T2',
    'FLAIR',
  ])

  await press('FLAIR')
  expect(files()).toHaveLength(2)
  expect(files()[1]).toContain('/scans/flair?v=')
  expect(screen.getByRole('button', { name: 'FLAIR' }).getAttribute('aria-pressed')).toBe('true')

  await press('T1 with contrast')
  expect(files()).toHaveLength(2)
})

test('the outline appears by itself, at the slice that shows most of it', async () => {
  const { files } = await open(LOOKING)
  expect(screen.queryByRole('checkbox', { name: 'Outline' })).toBeNull()
  expect(slice().value).toBe('78')

  now.shown = FOUND
  await pass(2000)

  expect(files().at(-1)).toBe(OUTLINE)
  expect(screen.getByRole('checkbox', { name: 'Outline' })).toBeTruthy()
  expect(screen.getByText('Tumor outline')).toBeTruthy()
  expect(slice().value).toBe('79')
  expect(view.goTo).toHaveBeenLastCalledWith([0.3, 0.6, 0.505])
})

test('a slice someone chose stays when the outline appears and the scan changes', async () => {
  await open(LOOKING)
  fireEvent.change(slice(), { target: { value: '100' } })

  now.shown = FOUND
  await pass(2000)
  await press('T2')

  expect(slice().value).toBe('100')
  expect(view.goTo).toHaveBeenLastCalledWith([0.3, 0.6, 99.5 / 155])
})

test('any picture can be shown large, and the slider then cuts that way', async () => {
  await open(FOUND)
  await press('From the front, show larger')

  expect(view.enlarge).toHaveBeenLastCalledWith('front')
  expect(screen.queryByRole('button', { name: 'From the front, show larger' })).toBeNull()
  expect(slice().max).toBe('240')
  expect(slice().getAttribute('aria-valuetext')).toBe(
    '145 of 240, counted from the back of the head',
  )
  fireEvent.change(slice(), { target: { value: '100' } })
  expect(view.goTo).toHaveBeenLastCalledWith([0.3, 99.5 / 240, 0.505])

  await press('From the side, show larger')
  fireEvent.change(slice(), { target: { value: '60' } })
  expect(view.goTo).toHaveBeenLastCalledWith([59.5 / 240, 99.5 / 240, 0.505])

  await press('From above, show larger')
  expect(view.enlarge).toHaveBeenLastCalledWith('above')
  expect(slice().max).toBe('155')
})

const isFull = () => screen.getByRole('region', { name: 'Scan viewer' }).classList.contains('full')

test('the viewer fills the window, even where the browser has no full screen', async () => {
  await open(FOUND)
  await press('Full screen')
  expect(isFull()).toBe(true)

  fireEvent.keyDown(document, { key: 'Escape' })
  expect(isFull()).toBe(false)
  expect(screen.getByRole('button', { name: 'Full screen' })).toBeTruthy()
})

test('the viewer takes the whole screen where it can, until the browser or the button ends it', async () => {
  const full: { element: Element | null } = { element: null }
  const change = (element: Element | null) => {
    full.element = element
    document.dispatchEvent(new Event('fullscreenchange'))
    return Promise.resolve()
  }
  Object.defineProperties(document, {
    fullscreenEnabled: { configurable: true, value: true },
    fullscreenElement: { configurable: true, get: () => full.element },
    exitFullscreen: { configurable: true, value: () => change(null) },
  })
  Object.defineProperty(HTMLElement.prototype, 'requestFullscreen', {
    configurable: true,
    value(this: Element) {
      return change(this)
    },
  })
  onTestFinished(() => {
    for (const name of ['fullscreenEnabled', 'fullscreenElement', 'exitFullscreen']) {
      Reflect.deleteProperty(document, name)
    }
    Reflect.deleteProperty(HTMLElement.prototype, 'requestFullscreen')
  })
  await open(FOUND)
  await press('Full screen')
  expect(full.element).toBe(screen.getByRole('region', { name: 'Scan viewer' }))

  await press('Exit full screen')
  expect(full.element).toBeNull()
  expect(isFull()).toBe(false)

  await press('Full screen')
  act(() => void change(null))
  expect(isFull()).toBe(false)

  // Pressed twice before the browser answered the first time.
  const answer: { now?: () => void } = {}
  Object.defineProperty(HTMLElement.prototype, 'requestFullscreen', {
    configurable: true,
    async value(this: Element) {
      await new Promise<void>((resolve) => (answer.now = resolve))
      await change(this)
    },
  })
  await press('Full screen')
  await press('Exit full screen')
  await act(async () => answer.now?.())
  await pass(100)
  expect(full.element).toBeNull()
})

test('watching for a minute downloads, draws and restarts nothing', async () => {
  const { files } = await open(FOUND)
  const before = { files: files().length, drawn: view.show.mock.calls.length }

  await pass(60_000)

  expect({ files: files().length, drawn: view.show.mock.calls.length }).toEqual(before)
  expect(startHeadView).toHaveBeenCalledOnce()
  expect(view.stop).not.toHaveBeenCalled()
})

test('moving, turning, fading and hiding ask the API for nothing', async () => {
  const { files } = await open(FOUND)
  const before = files().length

  fireEvent.change(slice(), { target: { value: '20' } })
  fireEvent.change(screen.getByRole('slider', { name: 'Outline strength' }), {
    target: { value: '40' },
  })
  expect(view.setStrength).toHaveBeenLastCalledWith(0.4)
  fireEvent.click(screen.getByRole('checkbox', { name: 'Outline' }))
  expect(view.setStrength).toHaveBeenLastCalledWith(0)
  fireEvent.click(screen.getByRole('checkbox', { name: 'Outline' }))
  expect(view.setStrength).toHaveBeenLastCalledWith(0.4)
  await press('In 3D, show larger')
  fireEvent.keyDown(screen.getByRole('application'), { key: 'ArrowRight' })
  expect(view.turn).toHaveBeenLastCalledWith(10, 0)
  await pass(0)

  expect(files()).toHaveLength(before)
})

test('an outline that won’t load leaves the rest, and can be tried again', async () => {
  now.broken = [OUTLINE]
  await open(FOUND)

  expect(screen.getByRole('alert').textContent).toContain('We couldn’t load the outline.')
  expect(screen.getByText('Pictures of the T1 with contrast scan.')).toBeTruthy()
  expect(screen.getByRole('list', { name: 'Steps' })).toBeTruthy()
  expect(screen.queryByRole('checkbox', { name: 'Outline' })).toBeNull()

  await press('Try again')
  expect(screen.getByRole('alert')).toBeTruthy()

  now.broken = []
  await press('Try again')
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByRole('checkbox', { name: 'Outline' })).toBeTruthy()
})

test('an outline that arrives damaged is reported too', async () => {
  view.show.mockResolvedValue({ hasOutline: false, widest: undefined })
  await open(FOUND)

  expect(screen.getByRole('alert').textContent).toContain('We couldn’t load the outline.')
})

test('a scan that won’t load can be tried again, and the others still work', async () => {
  now.broken = ['/scans/t1_contrast?']
  await open(LOOKING)
  expect(screen.getByRole('alert').textContent).toContain('We couldn’t load the scan.')

  await press('T2')
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByText('Pictures of the T2 scan.')).toBeTruthy()

  now.broken = []
  await press('T1 with contrast')
  await press('Try again')
  expect(screen.getByText('Pictures of the T1 with contrast scan.')).toBeTruthy()
})

test('a rerun never shows the last outline, not even while the scan is drawn again', async () => {
  const { files } = await open(FOUND)
  const before = files().length
  expect(screen.getByText('Tumor outline')).toBeTruthy()
  const finish = vi.fn<(tell: (drawn: Drawn) => void) => void>()
  view.show.mockReturnValue(new Promise(finish))

  const rerun = { ...analysisWith('done', 'running', 'waiting', 'waiting'), id: 'rerun' }
  now.shown = { ...LOOKING, analysis: rerun }
  await pass(2000)

  expect(document.querySelector('.scan-drawing')?.classList).toContain('hidden')
  expect(screen.getByText('Loading T1 with contrast…')).toBeTruthy()
  expect(screen.queryByText('Tumor outline')).toBeNull()

  finish.mock.lastCall?.[0]({ hasOutline: false, widest: undefined })
  await pass(0)
  expect(view.show).toHaveBeenLastCalledWith(expect.anything(), undefined)
  expect(document.querySelector('.scan-drawing')?.classList).not.toContain('hidden')
  expect(screen.getByText('Pictures of the T1 with contrast scan.')).toBeTruthy()
  expect(files()).toHaveLength(before)
})

test('a browser that can’t draw in 3D says so, and downloads nothing', async () => {
  getContext.mockReturnValue(null)
  const { files } = await open(FOUND)

  expect(screen.getByText(/This browser can’t show the scan in 3D/)).toBeTruthy()
  expect(screen.getByRole('list', { name: 'Steps' })).toBeTruthy()
  expect(files()).toEqual([])
  expect(startHeadView).not.toHaveBeenCalled()
})

test('losing the graphics later says the same', async () => {
  const { page } = await open(FOUND)
  const canvas = document.createElement('canvas')
  page.container.querySelector('.scan-drawing')?.append(canvas)

  act(() => {
    canvas.dispatchEvent(new Event('webglcontextlost'))
  })

  expect(screen.getByText(/This browser can’t show the scan in 3D/)).toBeTruthy()
})

test('leaving the page stops the drawing', async () => {
  const { page } = await open(FOUND)
  page.unmount()

  expect(view.stop).toHaveBeenCalledOnce()
})

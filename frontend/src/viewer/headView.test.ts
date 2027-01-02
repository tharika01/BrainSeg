import { SLICE_TYPE } from '@niivue/niivue'
import { beforeEach, expect, test, vi } from 'vitest'
import { startHeadView } from './headView.ts'

interface Opened {
  name: string
  opacity: number
}

// jsdom can't draw, so this stands in for NiiVue and keeps what it was told.
const { made, opening } = vi.hoisted(() => ({
  made: [] as {
    large: unknown
    opts: Record<string, unknown>
    volumes: Opened[]
    drawn: Opened[][]
  }[],
  opening: vi.fn<(options: { file: File }) => Promise<unknown>>(),
}))
vi.mock('@niivue/niivue', () => ({
  SLICE_TYPE: { AXIAL: 0, CORONAL: 1, SAGITTAL: 2, RENDER: 4 },
  NVImage: { loadFromFile: opening },
  Niivue: class {
    volumes: Opened[] = []
    drawn: Opened[][] = []
    scene = { crosshairPos: [0, 0, 0] }
    gl = { getExtension: () => null }
    addColormap = vi.fn<() => void>()
    attachToCanvas = vi.fn<() => Promise<void>>()
    large: unknown
    setCustomLayout(layout: { sliceType: unknown; position: number[] }[]) {
      this.large = layout.find(({ position }) => position[3] === 1)?.sliceType
    }
    setScale = vi.fn<() => void>()
    setRenderAzimuthElevation = vi.fn<() => void>()
    drawScene = vi.fn<() => void>()
    cleanup = vi.fn<() => void>()
    readonly opts: Record<string, unknown>
    constructor(opts: Record<string, unknown>) {
      this.opts = opts
      made.push(this)
    }
    setVolume() {
      this.drawn.push([...this.volumes])
    }
    setOpacity(index: number, opacity: number) {
      const volume = this.volumes[index]
      if (volume) {
        volume.opacity = opacity
      }
    }
  },
}))

async function start() {
  const view = await startHeadView(document.createElement('div'))
  const viewer = made.at(-1)
  if (!viewer) {
    throw new Error('No viewer was made')
  }
  return { view, viewer }
}

beforeEach(() => {
  document.documentElement.style.setProperty('--film', '#000000')
  document.documentElement.style.setProperty('--outline', '#9db4ff')
  opening
    .mockReset()
    .mockImplementation(({ file }) => Promise.resolve({ name: file.name, opacity: 1, hdr: null }))
})

test('the patient’s left is drawn on our right, as the page says', async () => {
  const { viewer } = await start()

  expect(viewer.opts['isRadiologicalConvention']).toBe(true)
})

test('the view someone chose is drawn large, where the page puts its name', async () => {
  const { view, viewer } = await start()
  expect(viewer.large).toBe(SLICE_TYPE.AXIAL)

  view.enlarge('3d')
  expect(viewer.large).toBe(SLICE_TYPE.RENDER)
})

test('a scan and its outline are drawn together, and the scan shows through', async () => {
  const { view, viewer } = await start()

  expect(await view.show(new Blob(), new Blob())).toMatchObject({ hasOutline: true })

  expect(viewer.drawn).toHaveLength(1)
  expect(viewer.volumes.map(({ name }) => name)).toEqual(['scan.nii.gz', 'outline.nii.gz'])
  expect(viewer.volumes[1]?.opacity).toBe(0.6)
})

test('a faded outline stays faded over the next scan', async () => {
  const { view, viewer } = await start()
  const outline = new Blob()
  await view.show(new Blob(), outline)
  view.setStrength(0.5)
  expect(viewer.volumes[1]?.opacity).toBe(0.3)

  await view.show(new Blob(), outline)

  expect(viewer.volumes[1]?.opacity).toBe(0.3)
  // The outline was opened only once.
  expect(opening).toHaveBeenCalledTimes(3)
})

test('an outline that can’t be opened is left out, and the scan is still drawn', async () => {
  const { view, viewer } = await start()
  opening.mockImplementation(({ file }) =>
    file.name.startsWith('outline') ? Promise.reject(new Error('?')) : Promise.resolve({}),
  )

  expect(await view.show(new Blob(), new Blob())).toEqual({ hasOutline: false, widest: undefined })
  expect(viewer.volumes).toHaveLength(1)
})

test('only the scan chosen last is drawn, even if an earlier one opens later', async () => {
  const { view, viewer } = await start()
  const slow: { finish?: (image: unknown) => void } = {}
  opening.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        slow.finish = resolve
      }),
  )
  const first = view.show(new Blob(), undefined)
  opening.mockResolvedValueOnce({ name: 'second' })
  await view.show(new Blob(), undefined)
  slow.finish?.({ name: 'first' })
  await first

  expect(viewer.drawn.map(([image]) => image?.name)).toEqual(['second'])
})

import { Niivue, NVImage, SLICE_TYPE } from '@niivue/niivue'
import { tokenColor } from '../scan/regions.ts'
import { arrange, type ViewName } from './views.ts'
import { type Spot, widestSpot } from './widestSpot.ts'

/** What a drawing shows. An outline that can't be opened is left out, and the scan stays. */
export interface Shown {
  hasOutline: boolean
  /** Where the outline is widest, unless it is empty. */
  widest: Spot | undefined
}

export interface HeadView {
  /** Draw a scan, and an outline over it if there is one. Rejects if the scan can't be opened. */
  show: (scan: Blob, outline: Blob | undefined) => Promise<Shown>
  /** Cut the head here. Each number runs from 0 to 1: toward the patient's right, front and top. */
  goTo: (spot: Spot) => void
  /** Show this view large, and the other three beside it. */
  enlarge: (name: ViewName) => void
  /** From 0, hidden, to 1. */
  setStrength: (strength: number) => void
  /** Turn the 3D view, in degrees. */
  turn: (sideways: number, upwards: number) => void
  stop: () => void
}

const OUTLINE_COLORS = 'tumor-outline'
// At full strength the scan still shows through, so the outline never hides what lies under it.
const MOST_OPAQUE = 0.6
// The head fills more of its small view.
const ZOOM_3D = 1.6
// Seen from the front and a little from above, turned to show one side.
const FIRST_ANGLE = { sideways: 205, upwards: 15 }
const MOST_UPWARDS = 90

// Left, top, width and height of each view, as a part of the whole. viewer.css puts the names here.
type Place = [number, number, number, number]
const BIG_WIDTH = 0.655
const SMALL_LEFT = 0.665
const LARGE: Place = [0, 0, BIG_WIDTH, 1]
const small = (row: number): Place => [SMALL_LEFT, row / 3, 1 - SMALL_LEFT, 1 / 3]
const KINDS: Record<ViewName, SLICE_TYPE> = {
  above: SLICE_TYPE.AXIAL,
  front: SLICE_TYPE.CORONAL,
  side: SLICE_TYPE.SAGITTAL,
  '3d': SLICE_TYPE.RENDER,
}
const layoutWith = (large: ViewName) =>
  arrange(large).map((name, place) => ({
    sliceType: KINDS[name],
    position: place === 0 ? LARGE : small(place - 1),
  }))

const toUnit = (name: string) => tokenColor(name).map((channel) => channel / 255)

function newViewer() {
  const viewer = new Niivue({
    // The patient's left is on our right, as in the previews and as doctors see scans.
    // ScanViewer.tsx says so on the page, so change both or neither.
    isRadiologicalConvention: true,
    isOrientationTextVisible: false,
    // Our own controls do the moving, so a finger or wheel on a scan still scrolls the page.
    interactive: false,
    crosshairWidth: 0,
    backColor: [...toUnit('--film'), 1],
    loadingText: '',
    logLevel: 'silent',
  })
  const [red, green, blue] = tokenColor('--outline')
  viewer.addColormap(OUTLINE_COLORS, {
    R: [red, red],
    G: [green, green],
    B: [blue, blue],
    A: [0, 255],
    I: [0, 255],
  })
  return viewer
}

const openScan = (file: Blob) =>
  NVImage.loadFromFile({ file: new File([file], 'scan.nii.gz'), colormap: 'gray' })

async function openOutline(file: Blob) {
  const image = await NVImage.loadFromFile({
    file: new File([file], 'outline.nii.gz'),
    colormap: OUTLINE_COLORS,
    cal_min: 0,
    cal_max: 1,
  })
  return { image, widest: widestSpot(image) }
}

/** Open each file once, and forget it when the page does. */
function remember<Opened>(open: (file: Blob) => Promise<Opened>) {
  const opened = new WeakMap<Blob, Promise<Opened>>()
  return (file: Blob) => {
    const image = opened.get(file) ?? open(file)
    opened.set(file, image)
    return image
  }
}

/** Put a viewer in this element. Rejects when the browser can't draw in 3D. */
export async function startHeadView(place: HTMLElement): Promise<HeadView> {
  const canvas = document.createElement('canvas')
  canvas.setAttribute('aria-hidden', 'true')
  place.append(canvas)
  const viewer = newViewer()
  await viewer.attachToCanvas(canvas)
  viewer.setCustomLayout(layoutWith('above'))
  viewer.setScale(ZOOM_3D)

  const scanIn = remember(openScan)
  const outlineIn = remember(openOutline)
  const angle = { ...FIRST_ANGLE }
  viewer.setRenderAzimuthElevation(angle.sideways, angle.upwards)
  let strength = 1
  let latest: symbol | undefined

  return {
    async show(scan, outline) {
      const mine = Symbol('shown')
      latest = mine
      const [image, over] = await Promise.all([
        scanIn(scan),
        outline && outlineIn(outline).catch(() => undefined),
      ])
      // Someone may have chosen another scan meanwhile. Only the last choice is drawn.
      if (latest === mine) {
        if (over) {
          over.image.opacity = strength * MOST_OPAQUE
        }
        // Both change in one drawing, so the scan never flickers or shows with another's outline.
        viewer.volumes = over ? [image, over.image] : [image]
        viewer.setVolume(image, 0)
      }
      return { hasOutline: Boolean(over), widest: over?.widest }
    },
    goTo(spot) {
      viewer.scene.crosshairPos = spot
      viewer.drawScene()
    },
    enlarge(name) {
      viewer.setCustomLayout(layoutWith(name))
      viewer.drawScene()
    },
    setStrength(next) {
      strength = next
      if (viewer.volumes.length > 1) {
        viewer.setOpacity(1, strength * MOST_OPAQUE)
      }
    },
    turn(sideways, upwards) {
      angle.sideways = (angle.sideways + sideways) % 360
      angle.upwards = Math.max(-MOST_UPWARDS, Math.min(MOST_UPWARDS, angle.upwards + upwards))
      viewer.setRenderAzimuthElevation(angle.sideways, angle.upwards)
    },
    stop() {
      latest = undefined
      viewer.cleanup()
      // Browsers allow only a few 3D drawings at once, so give this one back now.
      viewer.gl.getExtension('WEBGL_lose_context')?.loseContext()
      canvas.remove()
    },
  }
}

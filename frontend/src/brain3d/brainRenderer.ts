import { regionColors, tokenColor } from '../scan/regions.ts'
import type { SampleScan } from '../scan/sampleScan.ts'
import { type BrainOnGpu, putBrainOnGpu } from './gpu.ts'
import { type BrainView, glide, sameView } from './view.ts'

export interface BrainRenderer {
  /** Moves to a view: smoothly, or at once for people who ask for less motion. */
  show: (view: BrainView) => void
  /** Turns the brain, in radians. */
  turn: (sideways: number, upwards: number) => void
  stop: () => void
}

// Every pixel costs a walk through the scan, so very sharp screens draw at 1.5 at most.
const MAX_PIXEL_RATIO = 1.5
const FIELD = 1.12
const MOST_DOWN = -1.2
const MOST_UP = 1.5
// How far the "Identify the type" view zooms in. Zooming also moves the tumor to the middle.
const FULL_ZOOM = 1.9

const toUnit = (rgb: number[]) => rgb.map((channel) => channel / 255)

function setFixedInputs(gpu: BrainOnGpu, halfSize: number[]) {
  const { core, active, swelling } = regionColors()
  gpu.set('halfSize', halfSize)
  gpu.set('filmColor', toUnit(tokenColor('--film')))
  gpu.set('coreColor', toUnit(core))
  gpu.set('activeColor', toUnit(active))
  gpu.set('swellingColor', toUnit(swelling))
}

/** The box and the tumor in the drawing's own space, which is mirrored and has height second. */
function measure({ size, tumorCenter }: SampleScan) {
  const longest = Math.max(...size)
  const [width, depth, height] = size
  const [x, y, z] = tumorCenter
  return {
    halfSize: [width / longest, height / longest, depth / longest],
    tumor: [(width - 2 * x) / longest, (2 * z - height) / longest, (2 * y - depth) / longest],
  }
}

/** Matches the canvas's own pixels to its size on the page. */
function fitCanvas(canvas: HTMLCanvasElement): { width: number; height: number } {
  const ratio = Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO)
  const width = Math.floor(canvas.clientWidth * ratio)
  const height = Math.floor(canvas.clientHeight * ratio)
  if (canvas.width !== width || canvas.height !== height) {
    Object.assign(canvas, { width, height })
  }
  return { width, height }
}

/** Draws the scan as a brain on the canvas. Returns nothing if this device can't show 3D. */
export function startBrain(
  canvas: HTMLCanvasElement,
  scan: SampleScan,
  firstView: BrainView,
): BrainRenderer | undefined {
  const gpu = putBrainOnGpu(canvas, scan)
  if (!gpu) {
    return undefined
  }
  const lessMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const { halfSize, tumor } = measure(scan)
  setFixedInputs(gpu, halfSize)

  let sideways = 0.6
  let upwards = 0.85
  let target = firstView
  let view = firstView
  let frame = 0

  const draw = () => {
    frame = 0
    const { width, height } = fitCanvas(canvas)
    if (width === 0 || height === 0) {
      return
    }
    view = lessMotion.matches ? target : glide(view, target)
    const towardsTumor = (view.zoom - 1) / (FULL_ZOOM - 1)
    gpu.set('aspect', [FIELD * Math.max(1, width / height), FIELD * Math.max(1, height / width)])
    gpu.set('turn', [sideways, upwards])
    const lookAt = tumor.map((n) => n * towardsTumor)
    gpu.set('lookAt', lookAt)
    for (const [name, value] of Object.entries(view)) {
      gpu.set(name, value)
    }
    gpu.draw(width, height)

    if (!sameView(view, target)) {
      redraw()
    }
  }

  // Draws only when something changed, so an idle page costs nothing.
  const redraw = () => {
    frame ||= requestAnimationFrame(draw)
  }

  const resize = new ResizeObserver(redraw)
  resize.observe(canvas)

  return {
    show(next) {
      target = next
      redraw()
    },
    turn(moreSideways, moreUpwards) {
      sideways += moreSideways
      upwards = Math.max(MOST_DOWN, Math.min(MOST_UP, upwards + moreUpwards))
      redraw()
    },
    stop() {
      cancelAnimationFrame(frame)
      resize.disconnect()
      gpu.free()
    },
  }
}

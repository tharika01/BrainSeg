/**
 * What the 3D brain shows. Every number can glide from one view to the next, and each is an input
 * of the same name in shaders.ts.
 */
export interface BrainView {
  /** Share of the brain's height that is kept, 1 for all of it. */
  cut: number
  /** 0 for a solid brain, 1 for a see-through one. */
  glass: number
  /** 0 hides the tumor, 1 shows it. */
  tumor: number
  zoom: number
}

const GLIDE = 0.12
const CLOSE_ENOUGH = 0.002

function step(from: number, to: number): number {
  return Math.abs(to - from) > CLOSE_ENOUGH ? from + (to - from) * GLIDE : to
}

/** One frame of movement from one view towards another. */
export function glide(from: BrainView, to: BrainView): BrainView {
  return {
    cut: step(from.cut, to.cut),
    glass: step(from.glass, to.glass),
    tumor: step(from.tumor, to.tumor),
    zoom: step(from.zoom, to.zoom),
  }
}

export function sameView(a: BrainView, b: BrainView): boolean {
  return a.cut === b.cut && a.glass === b.glass && a.tumor === b.tumor && a.zoom === b.zoom
}

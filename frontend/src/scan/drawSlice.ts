import { regionColors } from './regions.ts'
import type { Modality, SampleScan } from './sampleScan.ts'

const OUTLINE_STRENGTH = 0.55

/** RGBA pixels of one slice seen from above, with the tumor regions tinted if asked. */
export function slicePixels(
  scan: SampleScan,
  modality: Modality,
  z: number,
  outlined: boolean,
): Uint8ClampedArray<ArrayBuffer> {
  const [width, height] = scan.size
  const { core, active, swelling } = regionColors()
  const colors = new Map([
    [1, core],
    [2, swelling],
    [4, active],
  ])
  const pixels = new Uint8ClampedArray(width * height * 4)

  for (let i = 0; i < width * height; i++) {
    const point = i + z * width * height
    const gray = scan.images[modality][point] ?? 0
    const color = outlined ? colors.get(scan.mask[point] ?? 0) : undefined
    const mixed = color?.map((c) => gray * (1 - OUTLINE_STRENGTH) + c * OUTLINE_STRENGTH)
    pixels.set([...(mixed ?? [gray, gray, gray]), 255], i * 4)
  }
  return pixels
}

import type { SampleScan } from './sampleScan.ts'

const image = () => new Uint8Array(32).fill(100)

/** A made-up 4 × 4 × 2 scan for tests: every point 100 bright, one point of each tumor region. */
export function tinyScan(): SampleScan {
  const mask = new Uint8Array(32)
  mask.set([1, 2, 4], 16)
  return {
    size: [4, 4, 2],
    columns: 2,
    tumorCenter: [1, 0, 1],
    images: { t1: image(), t1c: image(), t2: image(), flair: image() },
    mask,
  }
}

/** The four MRI types. Each makes different tissue bright. */
export type Modality = 't1' | 't1c' | 't2' | 'flair'

type Triple = [number, number, number]

export interface ScanLayout {
  /** Points along x (left to right), y (front to back) and z (bottom to top). One point is 1 mm. */
  size: Triple
  /** Each picture file is a sheet of slices, this many per row. */
  columns: number
}

export interface SampleScan extends ScanLayout {
  tumorCenter: Triple
  /** Brightness of every point, 0 to 255. */
  images: Record<Modality, Uint8Array>
  /** Region of every point: 0 none, 1 dead core, 2 swelling, 4 active tumor. The datasets use no 3. */
  mask: Uint8Array
}

/** To show another scan, replace the files in public/sample-scan. */
const FOLDER = '/sample-scan'

// Mask values are stored 60 apart so the picture can be checked by eye.
const MASK_STEP = 60

/** Cuts a sheet of slices (RGBA pixels) into one list of points, ordered x, then y, then z. */
export function readSheet(pixels: Uint8ClampedArray, { size, columns }: ScanLayout): Uint8Array {
  const [width, height, depth] = size
  const sheetWidth = width * columns
  const points = new Uint8Array(width * height * depth)

  for (let i = 0; i < points.length; i++) {
    const x = i % width
    const y = Math.floor(i / width) % height
    const z = Math.floor(i / (width * height))
    const sheetX = (z % columns) * width + x
    const sheetY = Math.floor(z / columns) * height + y
    points[i] = pixels[4 * (sheetY * sheetWidth + sheetX)] ?? 0
  }
  return points
}

const isTriple = (value: unknown): value is Triple =>
  Array.isArray(value) && value.length === 3 && value.every((n) => typeof n === 'number')

type ScanFacts = ScanLayout & Pick<SampleScan, 'tumorCenter'>

function isScanFacts(value: unknown): value is ScanFacts {
  return (
    typeof value === 'object' &&
    value !== null &&
    'size' in value &&
    isTriple(value.size) &&
    'tumorCenter' in value &&
    isTriple(value.tumorCenter) &&
    'columns' in value &&
    typeof value.columns === 'number'
  )
}

/** Tumor size in milliliters: 1,000 points of 1 mm³ each make one. */
export function tumorVolumeMl(scan: SampleScan): number {
  return scan.mask.reduce((count, region) => (region > 0 ? count + 1 : count), 0) / 1000
}

async function loadSheet(file: string, layout: ScanLayout): Promise<Uint8Array> {
  const image = new Image()
  image.src = `${FOLDER}/${file}`
  await image.decode()

  const canvas = document.createElement('canvas')
  canvas.width = image.width
  canvas.height = image.height
  const context = canvas.getContext('2d', { willReadFrequently: true })
  if (!context) {
    throw new Error('This browser can’t read the scan pictures')
  }
  context.drawImage(image, 0, 0)
  return readSheet(context.getImageData(0, 0, image.width, image.height).data, layout)
}

/** Loads the sample patient. Rejects when any file is missing or unreadable. */
export async function loadSampleScan(): Promise<SampleScan> {
  const response = await fetch(`${FOLDER}/scan.json`)
  if (!response.ok) {
    throw new Error('The sample scan is missing')
  }
  const layout: unknown = await response.json()
  if (!isScanFacts(layout)) {
    throw new Error('The sample scan’s description is incomplete')
  }
  const [t1, t1c, t2, flair, mask] = await Promise.all([
    loadSheet('t1.jpg', layout),
    loadSheet('t1c.jpg', layout),
    loadSheet('t2.jpg', layout),
    loadSheet('flair.jpg', layout),
    loadSheet('mask.png', layout),
  ])
  return {
    ...layout,
    images: { t1, t1c, t2, flair },
    mask: mask.map((value) => Math.round(value / MASK_STEP)),
  }
}

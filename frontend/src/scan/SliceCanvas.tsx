import { useEffect, useRef } from 'react'
import { slicePixels } from './drawSlice.ts'
import type { Modality, SampleScan } from './sampleScan.ts'

interface SliceCanvasProps {
  scan: SampleScan
  modality: Modality
  label: string
  outlined?: boolean
  /** Show only the area around the tumor. */
  closeUp?: boolean
}

function visibleArea({ size, tumorCenter }: SampleScan, closeUp: boolean) {
  const [width, height] = size
  if (!closeUp) {
    return { x: 0, y: 0, width, height }
  }
  const x = Math.min(width / 2, Math.max(0, tumorCenter[0] - width / 4))
  const y = Math.min(height / 2, Math.max(0, tumorCenter[1] - height / 4))
  return { x, y, width: width / 2, height: height / 2 }
}

/** One slice from above, through the middle of the tumor. */
export function SliceCanvas({
  scan,
  modality,
  label,
  outlined = false,
  closeUp = false,
}: SliceCanvasProps) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const area = visibleArea(scan, closeUp)

  useEffect(() => {
    const [width, height] = scan.size
    const pixels = slicePixels(scan, modality, scan.tumorCenter[2], outlined)
    const image = new ImageData(pixels, width, height)
    canvas.current?.getContext('2d')?.putImageData(image, -area.x, -area.y)
  }, [scan, modality, outlined, area.x, area.y])

  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- drawn point by point, so not an <img>
    <canvas ref={canvas} role="img" aria-label={label} width={area.width} height={area.height} />
  )
}

/** A place in the head. Each number runs from 0 to 1: toward the patient's right, front and top. */
export type Spot = [number, number, number]

/** The parts of an opened file that say what it holds and which way round it is. */
export interface OpenedFile {
  img?: ArrayLike<number> | undefined
  hdr: { dims: number[]; affine: number[][] } | null
}

/** How many points of the outline lie in each slice, for the three ways of slicing. */
function countPerSlice(points: ArrayLike<number>, [width, depth, height]: Spot) {
  const counts = [width, depth, height].map((slices) => new Uint32Array(slices))
  const add = (axis: number, slice: number) => {
    const along = counts[axis]
    if (along) {
      along[slice] = (along[slice] ?? 0) + 1
    }
  }
  for (let i = 0; i < points.length; i++) {
    if (points[i]) {
      add(0, i % width)
      add(1, Math.floor(i / width) % depth)
      add(2, Math.floor(i / (width * depth)))
    }
  }
  return counts
}

/** Where cutting the head shows most of the outline. Nothing if the outline is empty. */
export function widestSpot({ img, hdr }: OpenedFile): Spot | undefined {
  if (!img || !hdr) {
    return undefined
  }
  const [, width = 0, depth = 0, height = 0] = hdr.dims
  const counts = countPerSlice(img, [width, depth, height])
  if (counts.every((along) => along.every((count) => count === 0))) {
    return undefined
  }
  const fraction = (axis: number) => {
    const along = counts[axis] ?? new Uint32Array(1)
    const middle = (along.indexOf(Math.max(...along)) + 0.5) / along.length
    // A file may count from right to left, or from front to back. Its header says which.
    return (hdr.affine[axis]?.[axis] ?? 1) > 0 ? middle : 1 - middle
  }
  return [fraction(0), fraction(1), fraction(2)]
}

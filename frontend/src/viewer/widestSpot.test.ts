import { expect, test } from 'vitest'
import { widestSpot } from './widestSpot.ts'

// Four points wide, two deep and five high, as our files count them: from the patient's right to
// left, front to back and bottom to top.
const dims = [3, 4, 2, 5]
const affine = [
  [-1, 0, 0, 0],
  [0, -1, 0, 1],
  [0, 0, 1, 0],
]
const marked = (...points: [number, number, number][]) => {
  const img = new Uint8Array(4 * 2 * 5)
  for (const [x, y, z] of points) {
    img[x + 4 * y + 8 * z] = 1
  }
  return img
}

test('the spot is in the slices that hold most of the outline', () => {
  const img = marked([3, 0, 1], [3, 0, 2], [3, 1, 2], [2, 0, 2])

  // The last column in the file is the farthest left in the patient, so the lowest fraction.
  expect(widestSpot({ img, hdr: { dims, affine } })).toEqual([0.125, 0.75, 0.5])
})

test('a file that counts the other way gives the mirrored spot', () => {
  const turned = [[1, 0, 0, 0], [0, 1, 0, 0], affine[2] ?? []]

  expect(widestSpot({ img: marked([3, 0, 2]), hdr: { dims, affine: turned } })).toEqual([
    0.875, 0.25, 0.5,
  ])
})

test('an empty outline has no spot', () => {
  expect(widestSpot({ img: marked(), hdr: { dims, affine } })).toBeUndefined()
})

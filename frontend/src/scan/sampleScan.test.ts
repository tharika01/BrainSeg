import { slicePixels } from './drawSlice.ts'
import { loadSampleScan, readSheet, tumorVolumeMl } from './sampleScan.ts'
import { tinyScan } from './tinyScan.ts'
import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllGlobals()
  document.documentElement.removeAttribute('style')
})

test('a sheet of slices becomes points ordered x, then y, then z', () => {
  // Three slices of 2 × 2 on a sheet two slices wide; the fourth place is empty.
  const sheet = [
    [1, 2, 5, 6],
    [3, 4, 7, 8],
    [9, 10, 0, 0],
    [11, 12, 0, 0],
  ]
  const pixels = new Uint8ClampedArray(sheet.flat().flatMap((gray) => [gray, gray, gray, 255]))

  const points = readSheet(pixels, { size: [2, 2, 3], columns: 2 })

  expect([...points]).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
})

test('tumor size counts every region, 1,000 points to a milliliter', () => {
  expect(tumorVolumeMl(tinyScan())).toBeCloseTo(0.003)
})

test('only the outlined slice is tinted, in the region colors', () => {
  const style = document.documentElement.style
  style.setProperty('--region-core', '#ff0000')
  style.setProperty('--region-swelling', '#00ff00')
  style.setProperty('--region-active', '#0000ff')

  const plain = slicePixels(tinyScan(), 't1c', 1, false)
  const outlined = slicePixels(tinyScan(), 't1c', 1, true)

  expect(Array.from(plain.slice(0, 4))).toEqual([100, 100, 100, 255])
  expect(Array.from(outlined.slice(0, 16))).toEqual([
    185, 45, 45, 255, 45, 185, 45, 255, 45, 45, 185, 255, 100, 100, 100, 255,
  ])
})

test.each([
  ['the files are missing', new Response('Not found', { status: 404 }), 'missing'],
  // The development server answers a missing file with the home page.
  ['a web page comes back instead', new Response('<!doctype html>'), 'JSON'],
  ['the description is incomplete', Response.json({ size: [4, 4] }), 'incomplete'],
])('loading fails when %s', async (_, response, reason) => {
  vi.stubGlobal('fetch', () => Promise.resolve(response))
  await expect(loadSampleScan()).rejects.toThrow(reason)
})

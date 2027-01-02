import { expect, test } from 'vitest'
import { percentOf } from './percentOf.ts'

test.each([
  [0.82, '82%'],
  [0.825, '83%'],
  [0.994, '99%'],
  [0.995, 'over 99%'],
  [1, 'over 99%'],
  [0.005, '1%'],
  [0.004, 'under 1%'],
  [0, 'under 1%'],
])('%d reads as "%s"', (confidence, words) => {
  expect(percentOf(confidence)).toBe(words)
})

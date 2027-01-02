import { cleanup, render, screen } from '@testing-library/react'
import { RESULTS } from './results.ts'
import { TheModels } from './TheModels.tsx'
import { afterEach, expect, test } from 'vitest'

afterEach(cleanup)

test('shows each measured score with its range, and says it is not the final test', () => {
  const { container } = render(<TheModels />)
  const scores = [...container.querySelectorAll('.score > div:first-child')]
  expect(scores.slice(0, 3).map((row) => row.textContent)).toEqual([
    'Measurements69% (64 to 74)',
    'DenseNet-12167% (62 to 72)',
    'ResNet-1858% (53 to 63)',
  ])
  expect(scores).toHaveLength(12)
  expect(screen.getByText(/not the final test/)).toBeTruthy()
})

test('the average is the mean of the three types, give or take rounding', () => {
  const [average, ...types] = RESULTS
  const wrong = average?.scores.filter(({ percent }, model) => {
    const sum = types.reduce((total, { scores }) => total + (scores[model]?.percent ?? 0), 0)
    return Math.abs(sum / 3 - percent) > 1
  })
  expect(wrong).toEqual([])
})

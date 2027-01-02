import { cleanup, render, screen } from '@testing-library/react'
import { MODEL_NAMES, SCORE_GROUPS } from './modelScores.ts'
import { TheModels } from './TheModels.tsx'
import { afterEach, expect, test } from 'vitest'

afterEach(cleanup)

test('shows each measured score with its range, and says it is not the final test', () => {
  const { container } = render(<TheModels />)
  const scores = [...container.querySelectorAll('.score > div:first-child')]
  // Copied by hand from the tables in experiment 005, so a slip in either place shows.
  expect(scores.map((row) => row.textContent)).toEqual([
    'Measurements69% (64 to 74)',
    'DenseNet-12167% (62 to 72)',
    'ResNet-1858% (53 to 63)',
    'Measurements90% (87 to 92)',
    'DenseNet-12192% (89 to 94)',
    'ResNet-1892% (89 to 94)',
    'Measurements68% (60 to 76)',
    'DenseNet-12167% (59 to 75)',
    'ResNet-1857% (49 to 66)',
    'Measurements50% (38 to 62)',
    'DenseNet-12142% (30 to 54)',
    'ResNet-1825% (16 to 37)',
  ])
  expect(screen.getByText(/not the final test/)).toBeTruthy()
})

test('the average is the mean of the three types, give or take rounding', () => {
  const [average, ...types] = SCORE_GROUPS
  const wrong = MODEL_NAMES.filter((model) => {
    const sum = types.reduce((total, { scores }) => total + scores[model].percent, 0)
    return Math.abs(sum / 3 - (average?.scores[model].percent ?? 0)) > 1
  })
  expect(wrong).toEqual([])
})

test('the drop at a new hospital comes with its ranges, and what did not change', () => {
  render(<TheModels />)
  const finding = screen.getByText(/UTSW patients/).textContent
  expect(finding).toContain('403 UTSW patients')
  expect(finding).toContain('66% (60 to 72) when it has learned from both hospitals')
  expect(finding).toContain('53% (49 to 58) when it has learned only from UCSF')
  expect(finding).toContain('no clear change')
})

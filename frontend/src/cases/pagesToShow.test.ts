import { expect, test } from 'vitest'
import { pagesToShow } from './pagesToShow.ts'

test.each([
  [1, 2, [1, 2]],
  [2, 3, [1, 2, 3]],
  [1, 9, [1, 2, 9]],
  [5, 9, [1, 4, 5, 6, 9]],
  [9, 9, [1, 8, 9]],
])('on page %i of %i, the links are %o', (page, pages, shown) => {
  expect(pagesToShow(page, pages)).toEqual(shown)
})

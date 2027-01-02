import { expect, test } from 'vitest'
import { readAddress } from './route.ts'

test.each([
  ['', { page: 'overview' }],
  ['#data', { page: 'overview' }],
  ['#cases', { page: 'cases' }],
  ['#cases/', { page: 'cases' }],
  ['#cases/7f3a9c52', { page: 'case', caseId: '7f3a9c52' }],
])('%s opens the right page', (address, route) => {
  expect(readAddress(address)).toEqual(route)
})

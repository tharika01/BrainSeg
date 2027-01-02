import { expect, test } from 'vitest'
import { readAddress } from './route.ts'

test.each([
  ['', { page: 'overview' }],
  ['#data', { page: 'overview' }],
  ['#cases', { page: 'cases', listPage: '1' }],
  ['#cases/', { page: 'cases', listPage: '1' }],
  ['#cases?page=2', { page: 'cases', listPage: '2' }],
  ['#cases/7f3a9c52', { page: 'case', caseId: '7f3a9c52' }],
])('%s opens the right page', (address, route) => {
  expect(readAddress(address)).toEqual(route)
})

import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ThemeSwitch } from './ThemeSwitch.tsx'
import { applyTheme, currentTheme } from './theme.ts'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

function deviceIs(theme: 'light' | 'dark') {
  vi.stubGlobal('matchMedia', () => ({ matches: theme === 'dark' }))
}

beforeEach(() => {
  localStorage.clear()
  delete document.documentElement.dataset.theme
})
afterEach(cleanup)

test.each(['light', 'dark'] as const)('starts on the device theme: %s', (theme) => {
  deviceIs(theme)
  expect(currentTheme()).toBe(theme)
})

test('switching changes the page and is remembered over the device theme', async () => {
  deviceIs('light')
  const { container } = render(<ThemeSwitch />)
  expect(container.querySelector('[data-icon="sun"]')).toBeTruthy()

  await userEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))

  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(currentTheme()).toBe('dark')
  expect(container.querySelector('[data-icon="moon"]')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeTruthy()
})

test('a saved choice is applied on the next visit', () => {
  deviceIs('light')
  localStorage.setItem('theme', 'dark')
  applyTheme(currentTheme())
  expect(document.documentElement.dataset.theme).toBe('dark')
})

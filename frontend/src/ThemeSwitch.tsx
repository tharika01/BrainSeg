import { useState } from 'react'
import { chooseTheme, currentTheme } from './theme.ts'

// Drawn on a 24 × 24 grid. Each shows the theme that is on now.
const SUN =
  'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4'
const MOON = 'M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z'

export function ThemeSwitch() {
  const [theme, setTheme] = useState(currentTheme)
  const other = theme === 'dark' ? 'light' : 'dark'
  // The symbol says what is on, so the words say what a click does.
  const action = `Switch to ${other} theme`

  return (
    <button
      type="button"
      className="button icon-button"
      aria-label={action}
      title={action}
      onClick={() => {
        chooseTheme(other)
        setTheme(other)
      }}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true" data-icon={theme === 'dark' ? 'moon' : 'sun'}>
        <path d={theme === 'dark' ? MOON : SUN} />
      </svg>
    </button>
  )
}

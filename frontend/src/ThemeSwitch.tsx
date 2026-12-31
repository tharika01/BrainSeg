import { useState } from 'react'
import { chooseTheme, currentTheme } from './theme.ts'

export function ThemeSwitch() {
  const [theme, setTheme] = useState(currentTheme)
  const other = theme === 'dark' ? 'light' : 'dark'

  return (
    <button
      type="button"
      className="button"
      onClick={() => {
        chooseTheme(other)
        setTheme(other)
      }}
    >
      {other === 'dark' ? 'Dark theme' : 'Light theme'}
    </button>
  )
}

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App.tsx'
import './index.css'
import { applyTheme, currentTheme } from './theme.ts'

// Before the first render, so the page never flashes the wrong theme.
applyTheme(currentTheme())

const root = document.getElementById('root')
if (!root) {
  throw new Error('index.html needs an element with the id "root"')
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

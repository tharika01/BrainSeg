import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// First, so each page's own styles can override the shared ones.
import './index.css'
import { App } from './App.tsx'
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

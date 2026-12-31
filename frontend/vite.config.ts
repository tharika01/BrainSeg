import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Uncommon fixed ports, so BrainSeg never collides with another local project.
  server: { port: 5710, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8710' } },
  test: { environment: 'jsdom', globals: true },
})

import { useEffect, useState } from 'react'
import { ThemeSwitch } from './ThemeSwitch.tsx'

type ApiStatus = 'checking' | 'connected' | 'unreachable'

const MESSAGE: Record<ApiStatus, string> = {
  checking: 'Connecting to the API',
  connected: 'The API is running.',
  unreachable: 'The API isn’t running. Start both with “make dev”.',
}

export function App() {
  const [status, setStatus] = useState<ApiStatus>('checking')

  useEffect(() => {
    fetch('/api/health')
      .then((response) => setStatus(response.ok ? 'connected' : 'unreachable'))
      .catch(() => setStatus('unreachable'))
  }, [])

  return (
    <>
      <header className="site-header">
        <div className="wrap">
          <span className="logo">BrainSeg</span>
          <ThemeSwitch />
        </div>
      </header>
      <main className="wrap">
        <h1>BrainSeg</h1>
        <p role="status">{MESSAGE[status]}</p>
      </main>
    </>
  )
}

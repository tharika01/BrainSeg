import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'

interface Props {
  failure: RequestFailure
  onRetry?: (() => Promise<void>) | undefined
}

// Trying again can't bring back a case that is gone, or repair a broken link.
const HOPELESS = new Set(['case_not_found', 'invalid_request'])

/** What went wrong, and the way on from here. */
export function Problem({ failure, onRetry }: Props) {
  const [isRetrying, setIsRetrying] = useState(false)

  const tryAgain = async (retry: () => Promise<void>) => {
    setIsRetrying(true)
    await retry()
    setIsRetrying(false)
  }

  return (
    <div className="problem" role="alert">
      <p>{failure.message}</p>
      {HOPELESS.has(failure.code) ? (
        <a className="button" href="#cases">
          Go to Cases
        </a>
      ) : (
        onRetry && (
          // Not disabled while it asks, because that would drop the keyboard focus.
          <button
            type="button"
            className="button"
            aria-disabled={isRetrying}
            onClick={() => !isRetrying && void tryAgain(onRetry)}
          >
            {isRetrying ? 'Trying again…' : 'Try again'}
          </button>
        )
      )}
    </div>
  )
}

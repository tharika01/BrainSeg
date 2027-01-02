import { useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import { isHopeless } from './refusals.ts'

interface Props {
  failure: RequestFailure
  onRetry?: (() => Promise<void>) | undefined
  /** Where to go when trying again can't help. */
  wayOut?: { address: string; words: string }
}

const TO_CASES = { address: '#cases', words: 'Go to Cases' }

/** What went wrong, and the way on from here. */
export function Problem({ failure, onRetry, wayOut = TO_CASES }: Props) {
  const [isRetrying, setIsRetrying] = useState(false)

  const tryAgain = async (retry: () => Promise<void>) => {
    setIsRetrying(true)
    await retry()
    setIsRetrying(false)
  }

  return (
    <div className="problem" role="alert">
      <p>{failure.message}</p>
      {isHopeless(failure) ? (
        <a className="button" href={wayOut.address}>
          {wayOut.words}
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

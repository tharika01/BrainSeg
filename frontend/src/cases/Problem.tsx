import type { RequestFailure } from '../api/send.ts'

interface Props {
  failure: RequestFailure
  onRetry?: (() => void) | undefined
}

// Trying again can't bring back a case that is gone, or repair a broken link.
const HOPELESS = new Set(['case_not_found', 'invalid_request'])

/** What went wrong, and the way on from here. */
export function Problem({ failure, onRetry }: Props) {
  return (
    <div className="problem" role="alert">
      <p>{failure.message}</p>
      {HOPELESS.has(failure.code) ? (
        <a className="button" href="#cases">
          Go to Cases
        </a>
      ) : (
        onRetry && (
          <button type="button" className="button" onClick={onRetry}>
            Try again
          </button>
        )
      )}
    </div>
  )
}

import type { Problem } from './usePictures.ts'

/** What couldn't be loaded, and a way to ask again. The rest of the page stays as it is. */
export function FilmNote({
  message,
  problem: { isRetrying, onRetry },
}: {
  message: string
  problem: Problem
}) {
  return (
    <div className="film-problem" role="alert">
      <p>{message}</p>
      {/* Not disabled while it asks, because that would drop the keyboard focus. */}
      <button type="button" aria-disabled={isRetrying} onClick={() => !isRetrying && onRetry()}>
        {isRetrying ? 'Trying again…' : 'Try again'}
      </button>
    </div>
  )
}

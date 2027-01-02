import { addressOfLatestList } from '../route.ts'

/** The way back to the page of the list someone came from, as an arrow beside the case's name. */
export function BackToCases() {
  return (
    <a
      className="button icon-button"
      href={addressOfLatestList()}
      aria-label="All cases"
      title="All cases"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M19 12H5M11 6l-6 6 6 6" />
      </svg>
    </a>
  )
}

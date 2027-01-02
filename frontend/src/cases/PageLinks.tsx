import { addressOfPage } from '../route.ts'
import { pagesToShow } from './pagesToShow.ts'

/** The page numbers under the list. */
export function PageLinks({ page, pages }: { page: number; pages: number }) {
  return (
    <nav className="page-links" aria-label="Pages of cases">
      {page > 1 && (
        <a className="button" href={addressOfPage(page - 1)}>
          Previous page
        </a>
      )}
      {pagesToShow(page, pages).map((shown, index, all) => (
        <span key={shown}>
          {shown - (all[index - 1] ?? 0) > 1 && <span className="gap">…</span>}
          <a
            className="page-link"
            href={addressOfPage(shown)}
            aria-label={`Page ${shown}`}
            aria-current={shown === page ? 'page' : undefined}
          >
            {shown}
          </a>
        </span>
      ))}
      {page < pages && (
        <a className="button" href={addressOfPage(page + 1)}>
          Next page
        </a>
      )}
    </nav>
  )
}

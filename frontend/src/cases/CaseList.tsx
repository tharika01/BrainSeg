import type { CaseList as Listed, CaseRow } from '../api/types.ts'
import { addressOfCase } from '../route.ts'
import { PageLinks } from './PageLinks.tsx'
import { progressOf, STATUS_NAMES } from './words.ts'

function Row({ row }: { row: CaseRow }) {
  return (
    <li>
      <a className="case-row" href={addressOfCase(row.id)}>
        <span className={`case-picture ${row.preview_url ? '' : 'empty'}`}>
          {row.preview_url && (
            <img
              src={row.preview_url}
              alt=""
              onError={({ currentTarget }) => currentTarget.remove()}
            />
          )}
        </span>
        <span className="case-words">
          <span className="case-name">{row.name}</span>
          <span className="case-progress">{progressOf(row)}</span>
        </span>
        <span className={`case-status ${row.status}`}>{STATUS_NAMES[row.status]}</span>
      </a>
    </li>
  )
}

/** One page of cases, or an invitation to start the first. */
export function CaseList({ listed }: { listed: Listed }) {
  const { cases, page, page_size: size, total_cases: total, total_pages: pages } = listed
  if (total === 0) {
    return (
      <div className="no-cases">
        <h2>No cases yet</h2>
        <p>Start one, then add four MRI scans from the same visit.</p>
      </div>
    )
  }
  const first = (page - 1) * size + 1
  return (
    <>
      <ul className="case-rows" aria-label="Your cases">
        {cases.map((row) => (
          <Row key={row.id} row={row} />
        ))}
      </ul>
      {pages > 1 && (
        <div className="paging">
          <p>
            {first} to {first + cases.length - 1} of {total} cases
          </p>
          <PageLinks page={page} pages={pages} />
        </div>
      )}
    </>
  )
}

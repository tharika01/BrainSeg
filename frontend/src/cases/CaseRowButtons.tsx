import type { CaseRow } from '../api/types.ts'

export type Question = 'rename' | 'delete'

interface Props {
  row: CaseRow
  onAsk: (question: Question, row: CaseRow) => void
}

/** Rename and delete a case without opening it. Each button says which case it is for. */
export function CaseRowButtons({ row, onAsk }: Props) {
  const isAnalyzing = row.status === 'analyzing'
  return (
    <div className="row-buttons">
      <button
        type="button"
        className="button icon-button"
        aria-label={`Rename ${row.name}`}
        title="Rename"
        onClick={() => onAsk('rename', row)}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 20l1-4.5L16.5 4a2.1 2.1 0 0 1 3 3L8 18.5 4 20M14 6.5l3.5 3.5" />
        </svg>
      </button>
      <button
        type="button"
        className="button icon-button delete-button"
        aria-label={`Delete ${row.name}`}
        title={isAnalyzing ? 'To delete this case, cancel the analysis first.' : 'Delete'}
        disabled={isAnalyzing}
        onClick={() => onAsk('delete', row)}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5" />
        </svg>
      </button>
    </div>
  )
}

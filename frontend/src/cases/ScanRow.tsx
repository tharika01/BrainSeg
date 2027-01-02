import { type ChangeEvent, useRef } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Scan } from '../api/types.ts'
import type { ScanKind } from './scanTypes.ts'
import { useUpload } from './useUpload.ts'

interface ButtonProps {
  name: string
  onChoose: (file: File) => void
}

function ChooseFile({ name, onChoose }: ButtonProps) {
  const input = useRef<HTMLInputElement>(null)
  const choose = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const file = target.files?.[0]
    // Forget it, so choosing the same file again, perhaps after fixing it, still counts.
    target.value = ''
    if (file) {
      onChoose(file)
    }
  }
  return (
    <>
      <input
        ref={input}
        type="file"
        accept=".nii,.gz"
        hidden
        aria-label={`${name} file`}
        onChange={choose}
      />
      <button
        type="button"
        className="button main-button"
        aria-label={`Choose file for ${name}`}
        onClick={() => input.current?.click()}
      >
        Choose file
      </button>
    </>
  )
}

interface StateProps {
  name: string
  scan: Scan | undefined
  percent: number | undefined
  failure: RequestFailure | undefined
}

function Picture({ name, scan, percent, failure }: StateProps) {
  const refused = failure ? 'refused' : ''
  if (percent !== undefined) {
    return (
      <div className="scan-picture" aria-hidden="true">
        {percent}%
      </div>
    )
  }
  if (!scan) {
    return <div className={`scan-picture empty ${refused}`} />
  }
  return (
    <div className={`scan-picture ${refused}`}>
      <img
        key={scan.id}
        src={scan.preview_url}
        alt={`Middle of the ${name} scan`}
        // A missing picture doesn't matter to the analysis, so the row just goes without it.
        onError={({ currentTarget }) => currentTarget.remove()}
      />
    </div>
  )
}

function State({ name, scan, percent, failure }: StateProps) {
  if (percent !== undefined) {
    return (
      <div className="scan-state">
        <p>{percent < 100 ? `Uploading, ${percent}%` : 'Checking your scan'}</p>
        <progress value={percent} max={100} aria-label={`${name} upload`} />
      </div>
    )
  }
  return (
    <div className="scan-state">
      {scan && <p>{scan.file_name}</p>}
      {failure && (
        <p className="refused" role="alert">
          {failure.message}
        </p>
      )}
      {!scan && !failure && <p className="not-added">Not added yet</p>}
    </div>
  )
}

interface Props {
  kind: ScanKind
  path: string
  scan: Scan | undefined
  /** Runs when an upload is over, with the reason if it failed. */
  onUploadEnd: (failure?: RequestFailure) => Promise<void>
}

/** One of a case's four scans: what is in it now, and what can be done. */
export function ScanRow({ kind: { name, about }, path, scan, onUploadEnd }: Props) {
  const { percent, failure, start } = useUpload(path, onUploadEnd)
  const shown = { name, scan, percent, failure }

  return (
    <li className="scan-row">
      <Picture {...shown} />
      <div className="scan-name">
        <h2>{name}</h2>
        <p>{about}</p>
      </div>
      <State {...shown} />
      <div className="scan-buttons">
        {!scan && percent === undefined && <ChooseFile name={name} onChoose={start} />}
      </div>
    </li>
  )
}

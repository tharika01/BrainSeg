import { type Outcome, sendFile } from '../api/sendFile.ts'

/** One file on its way to a row, or one whose end nobody has seen yet. */
export interface RunningUpload {
  percent: number
  finished: Promise<Outcome>
  stop: () => void
  /** Called when `percent` changes, for the row that is on screen. */
  onProgress?: () => void
}

// Kept outside the page, because an upload carries on after someone opens another one. The row
// they come back to finds it here by the slot's address.
const uploads = new Map<string, RunningUpload>()

/** Start sending a file to a row. */
export function startUpload(path: string, file: File): RunningUpload {
  const stopping = new AbortController()
  const onProgress = (percent: number) => {
    upload.percent = percent
    upload.onProgress?.()
  }
  const upload: RunningUpload = {
    percent: 0,
    finished: sendFile(path, file, { onProgress, signal: stopping.signal }),
    stop: () => stopping.abort(),
  }
  // If it fails while no row is listening, the row someone returns to will say so.
  upload.finished.catch(() => undefined)
  uploads.set(path, upload)
  return upload
}

/** The upload a row should show, if there is one. */
export const uploadTo = (path: string) => uploads.get(path)

/** A row has shown how the upload ended, so there is nothing left to come back to. */
export function forgetUpload(path: string, upload: RunningUpload) {
  if (uploads.get(path) === upload) {
    uploads.delete(path)
  }
}

/** Only for tests, which must not see each other's uploads. */
export const forgetAllUploads = () => uploads.clear()

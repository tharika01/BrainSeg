import { failureFrom, isErrorReply, RequestFailure } from './send.ts'

// The API enforces this too. Checking first saves someone from sending a file that can't be used,
// and the browser can miss a reply that comes before the whole file has gone.
const MAX_FILE_BYTES = 50_000_000

const TOO_LARGE = new RequestFailure({
  code: 'too_large',
  message: 'This file is too large. The limit is 50 MB, or 500 MB unpacked.',
})
const INTERRUPTED = new RequestFailure({
  code: 'upload_interrupted',
  message: 'The upload didn’t finish. Check your connection, then try again.',
})

function readJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/** Make the browser ask before the page is closed or reloaded. It words the question itself.
 * A new function each time, so that one upload ending doesn't stop the question for another. */
const newLeaveWarning = () => (event: Event) => event.preventDefault()

/** Resolves to `stopped` when `signal` ended it: the person's choice, so not a failure. */
export type Outcome = 'sent' | 'stopped'

interface Options {
  onProgress: (percent: number) => void
  signal: AbortSignal
}

/**
 * Send a file's contents, and report how much has gone, from 0 to 100.
 * The file's own name is never sent: it may be a patient's.
 */
export function sendFile(
  path: string,
  file: File,
  { onProgress, signal }: Options,
): Promise<Outcome> {
  if (file.size > MAX_FILE_BYTES) {
    return Promise.reject(TOO_LARGE)
  }
  return new Promise((resolve, reject) => {
    // fetch() can't say how much of a file it has sent.
    const request = new XMLHttpRequest()
    request.open('PUT', path)
    request.setRequestHeader('Content-Type', 'application/octet-stream')
    request.upload.addEventListener('progress', ({ loaded, total }) => {
      onProgress(Math.floor((loaded / total) * 100))
    })
    request.upload.addEventListener('load', () => onProgress(100))
    request.addEventListener('error', () => reject(INTERRUPTED))
    request.addEventListener('load', () => {
      if (request.status === 200) {
        resolve('sent')
        return
      }
      const reply = readJson(request.responseText)
      reject(isErrorReply(reply) ? failureFrom(reply) : INTERRUPTED)
    })
    request.addEventListener('abort', () => resolve('stopped'))
    signal.addEventListener('abort', () => request.abort())
    // Here rather than in the page, because an upload carries on after someone opens another case.
    const ended = new AbortController()
    window.addEventListener('beforeunload', newLeaveWarning(), { signal: ended.signal })
    request.addEventListener('loadend', () => ended.abort())
    request.send(file)
  })
}

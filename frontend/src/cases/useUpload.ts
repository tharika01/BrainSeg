import { useState } from 'react'
import { RequestFailure } from '../api/send.ts'
import { sendFile } from '../api/sendFile.ts'

interface Upload {
  /** How much of the file has gone. At 100 it is being checked. Empty when nothing is uploading. */
  percent?: number
  failure?: RequestFailure | undefined
}

/**
 * One row's upload. `onEnd` runs when it is over, however it went, and the row keeps showing the
 * upload until then, so it never flashes back to empty while the page catches up.
 */
export function useUpload(path: string, onEnd: (failure?: RequestFailure) => Promise<void>) {
  const [upload, setUpload] = useState<Upload>({})

  const start = async (file: File) => {
    setUpload({ percent: 0 })
    let failure: RequestFailure | undefined
    try {
      await sendFile(path, file, (percent) => setUpload({ percent }))
    } catch (error) {
      failure = error instanceof RequestFailure ? error : undefined
    }
    await onEnd(failure)
    setUpload({ failure })
  }
  return { ...upload, start: (file: File) => void start(file) }
}

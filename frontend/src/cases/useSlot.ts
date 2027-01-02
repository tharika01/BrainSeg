import { useEffect, useEffectEvent, useRef } from 'react'
import { type RequestFailure, send } from '../api/send.ts'
import type { Scan } from '../api/types.ts'
import { forgetUpload, type RunningUpload, startUpload, uploadTo } from './runningUploads.ts'
import { useLatestChange } from './useLatestChange.ts'

const STILL_HERE = ' Your earlier scan is still here.'

// A file that had all gone may still be saved after Stop. A check takes about a second.
const SAVED_ANYWAY_MS = 2000

type Change = ReturnType<typeof useLatestChange>

/** Sending a file to the row, including one left running by an earlier visit to the page. */
function useUpload(path: string, scan: Scan | undefined, change: Change, reload: () => void) {
  const { follow, show, stopFollowing } = change
  const lookAgain = useRef<number>(undefined)

  const followUpload = async (upload: RunningUpload) => {
    const showProgress = () => show({ percent: upload.percent })
    showProgress()
    upload.onProgress = showProgress
    const wasSeen = await follow(
      async () => ({
        outcome: (await upload.finished) === 'sent' ? 'added' : 'upload stopped',
      }),
      scan && STILL_HERE,
    )
    if (wasSeen) {
      forgetUpload(path, upload)
    }
  }
  const stop = () => {
    const upload = uploadTo(path)
    upload?.stop()
    if (upload?.percent === 100) {
      lookAgain.current = window.setTimeout(reload, SAVED_ANYWAY_MS)
    }
  }

  const resume = useEffectEvent(() => {
    const upload = uploadTo(path)
    if (upload) {
      void followUpload(upload)
    }
  })
  useEffect(() => {
    resume()
    return () => {
      stopFollowing()
      window.clearTimeout(lookAgain.current)
    }
  }, [stopFollowing])

  return { choose: (file: File) => void followUpload(startUpload(path, file)), stop }
}

/** What one row is doing, and what can be done with it. */
export function useSlot(
  path: string,
  scan: Scan | undefined,
  onChangeEnd: (reason?: RequestFailure) => Promise<void>,
) {
  const change = useLatestChange(scan, onChangeEnd, () => {
    // From the first moment, so a row with an upload running never looks empty.
    const upload = uploadTo(path)
    return upload ? { percent: upload.percent } : {}
  })
  const { percent, isRemoving = false, refusal, outcome } = change
  const { choose, stop } = useUpload(path, scan, change, () => void onChangeEnd())

  const remove = () => {
    change.show({ isRemoving: true })
    void change.follow(async () => {
      await send(path, { method: 'DELETE' })
      return { outcome: 'removed' }
    })
  }

  return { percent, isRemoving, refusal, outcome, choose, stop, remove }
}

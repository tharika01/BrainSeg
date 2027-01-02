import { useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import { sendFile } from '../api/sendFile.ts'
import type { Scan } from '../api/types.ts'

interface Attempt {
  /** How much of the file has gone. At 100 it is being checked. Empty when nothing is uploading. */
  percent?: number
  isRemoving?: boolean
  refusal?: { message: string; whenIn: string | undefined }
  /** What just happened, for people who listen to the page rather than look at it. */
  outcome?: 'added' | 'removed' | 'upload stopped'
}

const STILL_HERE = ' Your earlier scan is still here.'

/**
 * What one row is doing. `onEnd` runs when a change is over, however it went, and the row keeps
 * showing the change until then, so it never flashes back while the page catches up.
 */
export function useSlot(
  path: string,
  scan: Scan | undefined,
  onEnd: (failure?: RequestFailure) => Promise<void>,
) {
  const [attempt, setAttempt] = useState<Attempt>({})
  const upload = useRef<AbortController>(undefined)

  const change = async (work: () => Promise<Attempt>, advice = '') => {
    try {
      const result = await work()
      await onEnd()
      setAttempt(result)
    } catch (error) {
      const failure = error instanceof RequestFailure ? error : undefined
      await onEnd(failure)
      setAttempt(
        failure ? { refusal: { message: failure.message + advice, whenIn: scan?.id } } : {},
      )
    }
  }

  const choose = (file: File) => {
    const stopping = new AbortController()
    upload.current = stopping
    setAttempt({ percent: 0 })
    const onProgress = (percent: number) => setAttempt({ percent })
    void change(async () => {
      const sent = await sendFile(path, file, { onProgress, signal: stopping.signal })
      return { outcome: sent === 'stopped' ? 'upload stopped' : 'added' }
    }, scan && STILL_HERE)
  }
  const remove = () => {
    setAttempt({ isRemoving: true })
    void change(async () => {
      await send(path, { method: 'DELETE' })
      return { outcome: 'removed' }
    })
  }

  const { percent, isRemoving = false, refusal, outcome } = attempt
  return {
    percent,
    isRemoving,
    outcome,
    // If the slot changed after all, only the reply was lost, and the reason no longer holds.
    refusal: refusal?.whenIn === scan?.id ? refusal?.message : undefined,
    choose,
    stop: () => upload.current?.abort(),
    remove,
  }
}

import { useEffect, useState } from 'react'
import { loadSampleScan, type SampleScan } from './sampleScan.ts'

export type ScanState = SampleScan | 'loading' | 'unavailable'

/** The sample patient, or why there is nothing to show yet. */
export function useSampleScan(): ScanState {
  const [state, setState] = useState<ScanState>('loading')

  useEffect(() => {
    let left = false
    const update = (next: ScanState) => {
      if (!left) {
        setState(next)
      }
    }
    loadSampleScan()
      .then(update)
      .catch(() => update('unavailable'))
    return () => {
      left = true
    }
  }, [])

  return state
}

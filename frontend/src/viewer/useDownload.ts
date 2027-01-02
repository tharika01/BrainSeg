import { useCallback, useEffect, useState } from 'react'

interface Kept {
  file?: Blob
  hasFailed?: boolean
  isAsking?: boolean
}

async function download(address: string, signal: AbortSignal): Promise<Blob> {
  // The API tells the browser to keep no copy, so a file lives only as long as this page.
  const response = await fetch(address, { signal })
  if (!response.ok) {
    throw new Error('The file did not arrive')
  }
  return response.blob()
}

const NOTHING_YET: Kept = { isAsking: true }

/**
 * The file at an address, once it has arrived. Every file is kept while the page is open, so going
 * back to an earlier one asks for nothing.
 */
export function useDownload(address: string | null) {
  const [kept, setKept] = useState<ReadonlyMap<string, Kept>>(new Map())
  const {
    file,
    hasFailed = false,
    isAsking = false,
  } = (address && kept.get(address)) || NOTHING_YET

  useEffect(() => {
    if (!address || !isAsking) {
      return undefined
    }
    const asking = new AbortController()
    const keep = (result: Kept) => {
      if (!asking.signal.aborted) {
        setKept((before) => new Map(before).set(address, result))
      }
    }
    download(address, asking.signal).then(
      (arrived) => keep({ file: arrived }),
      () => keep({ hasFailed: true }),
    )
    return () => asking.abort()
  }, [address, isAsking])

  /** Ask again. It still counts as failed until a file arrives, so its message stays. */
  const tryAgain = useCallback(() => {
    if (address) {
      setKept((before) => new Map(before).set(address, { hasFailed: true, isAsking: true }))
    }
  }, [address])

  return { file, hasFailed, isAsking: Boolean(address) && isAsking, tryAgain }
}

export type Download = ReturnType<typeof useDownload>

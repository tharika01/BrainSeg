import { useCallback, useEffect, useRef, useState } from 'react'
import { RequestFailure } from './send.ts'

type Load<Reply> = (signal: AbortSignal) => Promise<Reply>

interface Loaded<Reply> {
  load: Load<Reply>
  reply?: Reply
  failure?: RequestFailure
}

/**
 * What a request returns, kept on screen while `reload` asks again.
 * Keep `load` the same between renders (useCallback), because a new one means a new request.
 */
export function useReply<Reply>(load: Load<Reply>) {
  const [loaded, setLoaded] = useState<Loaded<Reply>>({ load })
  const latest = useRef<AbortController>(undefined)

  const reload = useCallback(async () => {
    // Only the newest request counts, so replies can't arrive in the wrong order.
    latest.current?.abort()
    const asking = new AbortController()
    latest.current = asking
    try {
      const reply = await load(asking.signal)
      if (!asking.signal.aborted) {
        setLoaded({ load, reply })
      }
    } catch (error) {
      if (!asking.signal.aborted && error instanceof RequestFailure) {
        // Keep what is on screen: an older copy beats an empty page.
        setLoaded((last) => ({ ...(last.load === load ? last : { load }), failure: error }))
      }
    }
  }, [load])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- the state is set after the reply
    void reload()
    return () => latest.current?.abort()
  }, [reload])

  /** Show what another request returned, such as the case after a rename. */
  const replace = useCallback(
    (reply: Reply) => {
      // An answer still on its way is older than this one.
      latest.current?.abort()
      setLoaded({ load, reply })
    },
    [load],
  )

  // A reply for the page just left must not show on the new one.
  const { reply, failure } = loaded.load === load ? loaded : {}
  return { reply, failure, reload, replace }
}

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
  const settled = useRef<Promise<void>>(undefined)

  const ask = useCallback(
    async (asking: AbortController) => {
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
      if (latest.current === asking) {
        latest.current = undefined
      } else {
        // A newer request took over, so wait for that one's answer.
        await settled.current
      }
    },
    [load],
  )

  /** Ask again. It is finished once the newest answer is on screen. */
  const reload = useCallback(() => {
    // Only the newest request counts, so replies can't arrive in the wrong order.
    latest.current?.abort()
    latest.current = new AbortController()
    settled.current = ask(latest.current)
    return settled.current
  }, [ask])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- the state is set after the reply
    void reload()
    return () => latest.current?.abort()
  }, [reload])

  /** Show what another request returned, such as the case after a rename. */
  const replace = useCallback(
    (reply: Reply) => {
      setLoaded({ load, reply })
      // We can't tell which is newer, this or an answer still on its way, so ask once more.
      if (latest.current) {
        void reload()
      }
    },
    [load, reload],
  )

  // A reply for the page just left must not show on the new one.
  const { reply, failure } = loaded.load === load ? loaded : {}
  return { reply, failure, reload, replace }
}

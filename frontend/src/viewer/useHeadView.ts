import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react'
import type { HeadView, Shown, startHeadView } from './headView.ts'

/** What headView.ts gives once it has loaded. */
interface Library {
  startHeadView: typeof startHeadView
}

/** Whether this browser can draw in 3D at all. Asked before the large 3D library is loaded. */
export function canDrawIn3D() {
  const context = document.createElement('canvas').getContext('webgl2')
  // Browsers allow only a few of these at once.
  context?.getExtension('WEBGL_lose_context')?.loseContext()
  return Boolean(context)
}

/** Load the code that draws in 3D. It is about 3 MB, so only a page that shows a scan asks. */
function useLibrary() {
  const [library, setLibrary] = useState<Library>()
  const [hasFailed, setHasFailed] = useState(false)
  const [isAsking, setIsAsking] = useState(true)

  useEffect(() => {
    if (!isAsking) {
      return undefined
    }
    let isGone = false
    const settle = (arrived: Library | undefined) => {
      if (!isGone) {
        setLibrary(arrived)
        setHasFailed(!arrived)
        setIsAsking(false)
      }
    }
    import('./headView.ts').then(settle, () => settle(undefined))
    return () => {
      isGone = true
    }
  }, [isAsking])

  const tryAgain = useCallback(() => setIsAsking(true), [])
  return { library, hasFailed, isAsking, tryAgain }
}

/** Keep one 3D viewer in an element for as long as the page shows it. */
export function useHeadView(onUnavailable: () => void) {
  const place = useRef<HTMLDivElement>(null)
  const { library, ...loading } = useLibrary()
  const [view, setView] = useState<HeadView>()
  const giveUp = useEffectEvent(onUnavailable)

  useEffect(() => {
    const element = place.current
    if (!element || !library) {
      return undefined
    }
    let isGone = false
    let started: HeadView | undefined
    const lose = () => {
      if (!isGone) {
        giveUp()
      }
    }
    // The system can take the graphics chip away, for example after sleep. This event doesn't
    // travel up from the canvas, so it is caught on its way down.
    element.addEventListener('webglcontextlost', lose, true)
    const keep = (ready: HeadView) => {
      if (isGone) {
        ready.stop()
      } else {
        started = ready
        setView(ready)
      }
    }
    library.startHeadView(element).then(keep, lose)
    return () => {
      isGone = true
      element.removeEventListener('webglcontextlost', lose, true)
      started?.stop()
    }
  }, [library])

  return { place, view, loading }
}

interface Drawn extends Partial<Shown> {
  scan: Blob
  outline: Blob | undefined
  /** The scan arrived but isn't a file we can open. */
  isUnreadable: boolean
}

/** Draw these files. Returns what is on screen, which trails behind what was asked for. */
export function useDrawing(
  view: HeadView | undefined,
  scan: Blob | undefined,
  outline: Blob | undefined,
) {
  const [drawn, setDrawn] = useState<Drawn>()
  useEffect(() => {
    if (!view || !scan) {
      return undefined
    }
    let isOld = false
    const report = (result: Partial<Drawn>) => {
      if (!isOld) {
        setDrawn({ scan, outline, isUnreadable: false, ...result })
      }
    }
    view.show(scan, outline).then(report, () => report({ isUnreadable: true }))
    return () => {
      isOld = true
    }
  }, [view, scan, outline])
  return drawn
}

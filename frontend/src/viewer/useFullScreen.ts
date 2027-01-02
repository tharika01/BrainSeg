import { useEffect, useRef, useState } from 'react'

/**
 * Let an element fill the window, and the whole screen where the browser allows it. Some phones and
 * embedded browsers don't, so the page fills the window by itself and never waits for an answer.
 */
export function useFullScreen<Element extends HTMLElement>() {
  const element = useRef<Element>(null)
  const [isFull, setIsFull] = useState(false)

  // The browser may answer only after someone has left again.
  const wantsFull = useRef(false)

  const leave = () => {
    wantsFull.current = false
    setIsFull(false)
    if (document.fullscreenElement) {
      void document.exitFullscreen()
    }
  }
  const enter = async () => {
    wantsFull.current = true
    setIsFull(true)
    if (document.fullscreenEnabled) {
      await element.current?.requestFullscreen().catch(() => undefined)
    }
    if (!wantsFull.current && document.fullscreenElement) {
      await document.exitFullscreen()
    }
  }

  useEffect(() => {
    if (!isFull) {
      return undefined
    }
    // On a full screen the browser keeps Escape for itself, and only says that it ended.
    const end = () => {
      wantsFull.current = false
      setIsFull(false)
    }
    const leaveOnEscape = ({ key }: KeyboardEvent) => key === 'Escape' && end()
    const look = () => !document.fullscreenElement && end()
    document.addEventListener('keydown', leaveOnEscape)
    document.addEventListener('fullscreenchange', look)
    return () => {
      document.removeEventListener('keydown', leaveOnEscape)
      document.removeEventListener('fullscreenchange', look)
    }
  }, [isFull])

  return { element, isFull, toggle: isFull ? leave : () => void enter() }
}

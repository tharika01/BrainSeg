import { useEffect, useRef, useState } from 'react'

/**
 * Let an element fill the window, and the whole screen where the browser allows it. Some phones and
 * embedded browsers don't, so the page fills the window by itself and never waits for an answer.
 */
export function useFullScreen<Element extends HTMLElement>() {
  const element = useRef<Element>(null)
  const [isFull, setIsFull] = useState(false)

  const leave = () => {
    setIsFull(false)
    if (document.fullscreenElement) {
      void document.exitFullscreen()
    }
  }
  const enter = () => {
    setIsFull(true)
    if (document.fullscreenEnabled) {
      void element.current?.requestFullscreen().catch(() => undefined)
    }
  }

  useEffect(() => {
    if (!isFull) {
      return undefined
    }
    // On a full screen the browser keeps Escape for itself, and only says that it ended.
    const leaveOnEscape = ({ key }: KeyboardEvent) => key === 'Escape' && setIsFull(false)
    const look = () => !document.fullscreenElement && setIsFull(false)
    document.addEventListener('keydown', leaveOnEscape)
    document.addEventListener('fullscreenchange', look)
    return () => {
      document.removeEventListener('keydown', leaveOnEscape)
      document.removeEventListener('fullscreenchange', look)
    }
  }, [isFull])

  return { element, isFull, toggle: isFull ? leave : enter }
}

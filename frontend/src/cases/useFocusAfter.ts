import { useEffect, useRef, useState } from 'react'

/**
 * Move the focus to an element each time something new has just happened. The button that did it
 * has gone by then, and the browser would send someone back to the top of the page.
 */
export function useFocusAfter<Element extends HTMLElement>(event: string | undefined) {
  const element = useRef<Element>(null)
  useEffect(() => {
    if (event) {
      element.current?.focus()
    }
  }, [event])
  return element
}

/** What just happened, unless it happened before someone moved to the analysis they see now. */
export function useFreshEvent(event: string | undefined, openedId: string | undefined) {
  const [seen, setSeen] = useState<{ openedId: string | undefined; event?: string | undefined }>({
    openedId,
  })
  if (seen.openedId !== openedId) {
    setSeen({ openedId, event })
  }
  return event === seen.event ? undefined : event
}

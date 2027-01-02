import { useEffect } from 'react'

/** Name the browser tab after the page. */
export function useTitle(title: string) {
  useEffect(() => {
    document.title = title
  }, [title])
}

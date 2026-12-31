import { useSyncExternalStore } from 'react'

export type Page = 'overview' | 'cases'

function currentPage(): Page {
  return window.location.hash === '#cases' ? 'cases' : 'overview'
}

function onHashChange(notify: () => void) {
  window.addEventListener('hashchange', notify)
  return () => window.removeEventListener('hashchange', notify)
}

/** The tab named in the address. Overview's own sections (#data) stay on Overview. */
export function usePage(): Page {
  return useSyncExternalStore(onHashChange, currentPage)
}

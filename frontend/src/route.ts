import { useSyncExternalStore } from 'react'

export type Route = { page: 'overview' } | { page: 'cases' } | { page: 'case'; caseId: string }

const currentAddress = () => window.location.hash

function onHashChange(notify: () => void) {
  window.addEventListener('hashchange', notify)
  return () => window.removeEventListener('hashchange', notify)
}

/** Read an address such as #cases/7f3a… Overview's own sections (#data) stay on Overview. */
export function readAddress(address: string): Route {
  const [tab, caseId] = address.slice(1).split('/')
  if (tab !== 'cases') {
    return { page: 'overview' }
  }
  return caseId ? { page: 'case', caseId } : { page: 'cases' }
}

/** The address bar, kept up to date. */
export function useAddress(): string {
  return useSyncExternalStore(onHashChange, currentAddress)
}

export function openCase(caseId: string) {
  window.location.hash = `#cases/${caseId}`
}

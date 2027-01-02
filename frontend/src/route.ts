import { useSyncExternalStore } from 'react'

export type Route =
  { page: 'overview' } | { page: 'cases'; listPage: string } | { page: 'case'; caseId: string }

const currentAddress = () => window.location.hash

function onHashChange(notify: () => void) {
  window.addEventListener('hashchange', notify)
  return () => window.removeEventListener('hashchange', notify)
}

/** Read an address such as #cases/7f3a… Overview's own sections (#data) stay on Overview. */
export function readAddress(address: string): Route {
  const [path = '', query] = address.slice(1).split('?')
  const [tab, caseId] = path.split('/')
  if (tab !== 'cases') {
    return { page: 'overview' }
  }
  // The API decides whether a page number makes sense, so it stays as it was typed.
  const listPage = new URLSearchParams(query).get('page') ?? '1'
  return caseId ? { page: 'case', caseId } : { page: 'cases', listPage }
}

/** The address bar, kept up to date. */
export function useAddress(): string {
  return useSyncExternalStore(onHashChange, currentAddress)
}

export const addressOfCase = (caseId: string) => `#cases/${caseId}`

export const addressOfPage = (listPage: number) =>
  listPage === 1 ? '#cases' : `#cases?page=${listPage}`

// Which page of the list someone was last on, so they return to it and not to the start.
let latestListPage = 1

export function rememberListPage(listPage: number) {
  latestListPage = listPage
}

/** Go back to the list. Replacing means the Back button can't lead to a case that is gone. */
export function leaveDeletedCase() {
  window.location.replace(addressOfPage(latestListPage))
}

export function openCase(caseId: string) {
  window.location.hash = addressOfCase(caseId)
}

import { useSyncExternalStore } from 'react'

export type Route =
  | { page: 'overview' }
  | { page: 'cases'; listPage: string }
  /** With an analysis ID, the page shows that analysis instead of the case's newest one. */
  | { page: 'case'; caseId: string; analysisId: string | undefined }

const currentAddress = () => window.location.hash

function onHashChange(notify: () => void) {
  window.addEventListener('hashchange', notify)
  return () => window.removeEventListener('hashchange', notify)
}

/** Read an address such as #cases/7f3a… Overview's own sections (#data) stay on Overview. */
export function readAddress(address: string): Route {
  const [path = '', query] = address.slice(1).split('?')
  const [tab, caseId, part, analysisId] = path.split('/')
  if (tab !== 'cases') {
    return { page: 'overview' }
  }
  // The API decides whether a page number makes sense, so it stays as it was typed.
  const listPage = new URLSearchParams(query).get('page') ?? '1'
  if (!caseId) {
    return { page: 'cases', listPage }
  }
  return { page: 'case', caseId, analysisId: (part === 'analyses' && analysisId) || undefined }
}

/** The address bar, kept up to date. */
export function useAddress(): string {
  return useSyncExternalStore(onHashChange, currentAddress)
}

export const addressOfCase = (caseId: string) => `#cases/${caseId}`

export const addressOfAnalysis = (caseId: string, analysisId: string) =>
  `${addressOfCase(caseId)}/analyses/${analysisId}`

export const addressOfPage = (listPage: number) =>
  listPage === 1 ? '#cases' : `#cases?page=${listPage}`

// Which page of the list someone was last on, so they return to it and not to the start.
let latestListPage = 1

export function rememberListPage(listPage: number) {
  latestListPage = listPage
}

export const addressOfLatestList = () => addressOfPage(latestListPage)

/** Go back to the list, unless someone has already gone somewhere else. */
export function leaveDeletedCase(caseId: string) {
  const route = readAddress(window.location.hash)
  if (route.page === 'case' && route.caseId === caseId) {
    // Replacing means the Back button can't lead to a case that is gone.
    window.location.replace(addressOfLatestList())
  }
}

export function openCase(caseId: string) {
  window.location.hash = addressOfCase(caseId)
}

import { useEffect, useRef } from 'react'
import { CasePage } from './cases/CasePage.tsx'
import { CasesPage } from './cases/CasesPage.tsx'
import { OverviewPage } from './overview/OverviewPage.tsx'
import { readAddress, type Route, useAddress } from './route.ts'
import { SiteFooter } from './SiteFooter.tsx'
import { SiteHeader } from './SiteHeader.tsx'

function PageFor({ route }: { route: Route }) {
  switch (route.page) {
    case 'overview':
      return <OverviewPage />
    case 'cases':
      // A new page here too, so a box left open can't change the page someone moved to.
      return <CasesPage key={route.listPage} listPage={route.listPage} />
    case 'case':
      // A new page for each case, so nothing from the last one is left behind. Not for each
      // analysis, so the page goes on watching the newest one.
      return <CasePage key={route.caseId} caseId={route.caseId} analysisId={route.analysisId} />
  }
}

export function App() {
  const address = useAddress()
  const route = readAddress(address)
  const main = useRef<HTMLElement>(null)
  const previousAddress = useRef(address)

  // The browser looks for #data before React has drawn it, so go there once it exists.
  useEffect(() => {
    const target = document.getElementById(address.slice(1))
    if (target) {
      target.scrollIntoView({ behavior: 'instant' })
    } else {
      window.scrollTo({ top: 0, behavior: 'instant' })
      // The link just followed is gone, so a keyboard or screen reader starts at the new page.
      if (previousAddress.current !== address) {
        main.current?.focus({ preventScroll: true })
      }
    }
    previousAddress.current = address
  }, [address])

  return (
    <>
      <SiteHeader tab={route.page === 'overview' ? 'overview' : 'cases'} />
      <main ref={main} tabIndex={-1}>
        <PageFor route={route} />
      </main>
      <SiteFooter />
    </>
  )
}

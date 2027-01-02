import { useEffect } from 'react'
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
      return <CasesPage />
    case 'case':
      // A new page for each case, so nothing from the last one is left behind.
      return <CasePage key={route.caseId} caseId={route.caseId} />
  }
}

export function App() {
  const address = useAddress()
  const route = readAddress(address)

  // The browser looks for #data before React has drawn it, so go there once it exists.
  useEffect(() => {
    const target = document.getElementById(address.slice(1))
    if (target) {
      target.scrollIntoView({ behavior: 'instant' })
    } else {
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
  }, [address])

  return (
    <>
      <SiteHeader tab={route.page === 'overview' ? 'overview' : 'cases'} />
      <main>
        <PageFor route={route} />
      </main>
      <SiteFooter />
    </>
  )
}

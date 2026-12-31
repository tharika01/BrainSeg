import { useEffect } from 'react'
import { CasesPage } from './CasesPage.tsx'
import { OverviewPage } from './overview/OverviewPage.tsx'
import { type Page, usePage } from './route.ts'
import { SiteFooter } from './SiteFooter.tsx'
import { SiteHeader } from './SiteHeader.tsx'

const TITLE: Record<Page, string> = { overview: 'BrainSeg', cases: 'Cases · BrainSeg' }

export function App() {
  const page = usePage()

  // The browser looks for #data before React has drawn it, so go there once it exists.
  useEffect(() => {
    document.title = TITLE[page]
    const target = document.getElementById(window.location.hash.slice(1))
    target?.scrollIntoView({ behavior: 'instant' })
  }, [page])

  return (
    <>
      <SiteHeader page={page} />
      <main>{page === 'cases' ? <CasesPage /> : <OverviewPage />}</main>
      <SiteFooter />
    </>
  )
}

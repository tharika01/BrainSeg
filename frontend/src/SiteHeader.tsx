import type { Page } from './route.ts'
import { ThemeSwitch } from './ThemeSwitch.tsx'

const TABS: { page: Page; name: string }[] = [
  { page: 'overview', name: 'Overview' },
  { page: 'cases', name: 'Cases' },
]

export function SiteHeader({ page }: { page: Page }) {
  return (
    <header className="site-header">
      <div className="wrap">
        <a className="logo" href="#overview">
          BrainSeg
        </a>
        <nav aria-label="Main">
          {TABS.map((tab) => (
            <a
              key={tab.page}
              className="tab"
              href={`#${tab.page}`}
              aria-current={tab.page === page ? 'page' : undefined}
            >
              {tab.name}
            </a>
          ))}
        </nav>
        <ThemeSwitch />
      </div>
    </header>
  )
}

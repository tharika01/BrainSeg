import { ThemeSwitch } from './ThemeSwitch.tsx'

type Tab = 'overview' | 'cases'

const TABS: { id: Tab; name: string }[] = [
  { id: 'overview', name: 'Overview' },
  { id: 'cases', name: 'Cases' },
]

export function SiteHeader({ tab: open }: { tab: Tab }) {
  return (
    <header className="site-header">
      <div className="wrap">
        <a className="logo" href="#overview">
          BrainSeg
        </a>
        <nav aria-label="Main">
          {TABS.map((tab) => (
            <a
              key={tab.id}
              className="tab"
              href={`#${tab.id}`}
              aria-current={tab.id === open ? 'page' : undefined}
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

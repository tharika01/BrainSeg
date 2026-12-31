import { useEffect, useState } from 'react'

const SECTIONS = [
  { id: 'how', name: 'How it works' },
  { id: 'data', name: 'The data' },
  { id: 'models', name: 'The models' },
  { id: 'limits', name: 'What it can’t do' },
]

/** The section crossing a thin line 30% down the screen, which is where people read. */
function useSectionInView(): string | undefined {
  const [current, setCurrent] = useState<string>()

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          setCurrent((before) => {
            if (isIntersecting) {
              return target.id
            }
            return before === target.id ? undefined : before
          })
        }
      },
      { rootMargin: '-30% 0px -69% 0px' },
    )
    for (const { id } of SECTIONS) {
      const section = document.getElementById(id)
      if (section) {
        observer.observe(section)
      }
    }
    return () => observer.disconnect()
  }, [])

  return current
}

export function JumpNav() {
  const current = useSectionInView()

  return (
    <nav className="jump" aria-label="On this page">
      <div className="wrap">
        {SECTIONS.map(({ id, name }) => (
          <a
            key={id}
            className="tab"
            href={`#${id}`}
            aria-current={id === current ? 'location' : undefined}
          >
            {name}
          </a>
        ))}
      </div>
    </nav>
  )
}

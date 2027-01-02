import { useEffect, useRef } from 'react'
import { SampleCredit } from '../scan/SampleCredit.tsx'

/** Says what the sample can and can't show. It stays while any of the sample's scans do. */
export function SampleNotice({ takesFocus }: { takesFocus: boolean }) {
  const notice = useRef<HTMLParagraphElement>(null)

  useEffect(() => {
    // The button that added the sample has just gone. This keeps someone's place on the page, and
    // has the notice read aloud.
    if (takesFocus) {
      notice.current?.focus()
    }
  }, [takesFocus])

  return (
    <p ref={notice} className="sample-notice" tabIndex={-1}>
      <strong>Sample patient.</strong> Our models learned from this patient, so this shows how
      BrainSeg works, not how accurate it is. Scans from <SampleCredit />.
    </p>
  )
}

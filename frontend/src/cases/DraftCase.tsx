import { useEffect, useRef, useState } from 'react'
import type { RequestFailure } from '../api/send.ts'
import type { Case, ScanProblem } from '../api/types.ts'
import { SampleOffer } from './SampleOffer.tsx'
import { ScanRow } from './ScanRow.tsx'
import { namesOf, SCAN_TYPES } from './scanTypes.ts'
import { useStart } from './useStart.ts'
import './scanRows.css'

interface Props {
  shownCase: Case
  onChangeEnd: (failure?: RequestFailure) => Promise<void>
  onSampleAdded: () => Promise<void>
  onStarted: (started: Case) => void
  /** Someone pressed Change scans on this page, so the scans were there already. */
  hasChosenToChange: boolean
}

const WHY_NOT_TOGETHER: Record<ScanProblem['code'], string> = {
  same_scan_twice: 'Each row needs a different scan.',
  scans_do_not_line_up: 'The scans need to line up first.',
}

/** What keeps Start off, or undefined when nothing does. */
function whyOff({ missing_scans: missing, scan_problems: [problem] }: Case) {
  if (problem) {
    return WHY_NOT_TOGETHER[problem.code]
  }
  return missing.length > 0 ? `Still needed: ${namesOf(missing)}` : undefined
}

interface StartRowProps {
  reasonOff: string | undefined
  /** What to do before pressing Start, for someone who came to change a scan. */
  advice: string | undefined
  isStarting: boolean
  onStart: () => void
}

/** The button that starts the analysis, and why it is off when it is. */
function StartRow({ reasonOff, advice, isStarting, onStart }: StartRowProps) {
  const note = reasonOff ?? advice
  return (
    <div className="start-row">
      {/* Not disabled while it starts, because that would drop the keyboard focus. */}
      <button
        type="button"
        className="button main-button"
        disabled={reasonOff !== undefined}
        aria-disabled={isStarting}
        aria-describedby={note && 'before-start'}
        onClick={() => !isStarting && onStart()}
      >
        {isStarting ? 'Starting…' : 'Start analysis'}
      </button>
      {note && <p id="before-start">{note}</p>}
    </div>
  )
}

function WhatToAdd() {
  return (
    <p className="lead">
      Add four scans of the same patient from the same visit, as .nii or .nii.gz files. They must
      already be prepared: skull removed, lined up with each other, 240 × 240 × 155 points at 1 mm.
    </p>
  )
}

/** Someone who chose Change scans goes to the scans, and is told what to do until one changes. */
function useAdvice({ scans }: Case, hasChosenToChange: boolean) {
  const list = useRef<HTMLUListElement>(null)
  const scansNow = scans.map(({ id }) => id).join(' ')
  const [scansAtFirst] = useState(scansNow)
  useEffect(() => {
    if (hasChosenToChange) {
      list.current?.focus()
    }
  }, [hasChosenToChange])
  const isUnchanged = hasChosenToChange && scansNow === scansAtFirst
  return {
    list,
    advice: isUnchanged ? 'Replace the scan that’s wrong, then start again.' : undefined,
  }
}

/** A case whose scans can still change. */
export function DraftCase({ shownCase, onChangeEnd, onSampleAdded, ...rest }: Props) {
  const { onStarted, hasChosenToChange } = rest
  const { list, advice } = useAdvice(shownCase, hasChosenToChange)
  const { start, isStarting, refusal } = useStart({
    caseId: shownCase.id,
    onStarted,
    onRefused: onChangeEnd,
  })
  const holdsWholeSample =
    shownCase.missing_scans.length === 0 &&
    shownCase.scans.every(({ is_sample: isSample }) => isSample)

  return (
    <>
      {!holdsWholeSample && !hasChosenToChange && <WhatToAdd />}
      {shownCase.scan_problems.map(({ code, message }) => (
        <p key={`${code} ${message}`} className="problem" role="alert">
          {message}
        </p>
      ))}
      {refusal && (
        <p className="interrupted" role="alert">
          {refusal}
        </p>
      )}
      <ul
        ref={list}
        className="scan-rows"
        aria-label="Scans"
        aria-describedby={advice && 'before-start'}
        tabIndex={-1}
      >
        {SCAN_TYPES.map((kind) => (
          <ScanRow
            key={kind.type}
            kind={kind}
            path={`/api/cases/${shownCase.id}/scans/${kind.type}`}
            scan={shownCase.scans.find((scan) => scan.scan_type === kind.type)}
            onChangeEnd={onChangeEnd}
          />
        ))}
      </ul>
      <StartRow
        reasonOff={whyOff(shownCase)}
        advice={advice}
        isStarting={isStarting}
        onStart={() => void start()}
      />
      {shownCase.can_add_sample && (
        <SampleOffer
          path={`/api/cases/${shownCase.id}/sample-scans`}
          onAdded={onSampleAdded}
          onRefused={onChangeEnd}
        />
      )}
    </>
  )
}

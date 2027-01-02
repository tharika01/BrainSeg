import { useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import { isAboutTheCase } from './refusals.ts'

interface Props {
  path: string
  onAdded: () => Promise<void>
  onRefused: (reason: RequestFailure) => Promise<void>
}

/** For someone without scans: fill the case with the sample patient. */
export function SampleOffer({ path, onAdded, onRefused }: Props) {
  const [isAdding, setIsAdding] = useState(false)
  const [refusal, setRefusal] = useState<string>()

  const add = async () => {
    setIsAdding(true)
    setRefusal(undefined)
    try {
      await send(path, { method: 'POST' })
      await onAdded()
    } catch (error) {
      if (error instanceof RequestFailure) {
        await onRefused(error)
        // The page already says what is about the whole case.
        setRefusal(isAboutTheCase(error) ? undefined : error.message)
      }
    }
    setIsAdding(false)
  }

  return (
    <div className="sample-offer">
      <p>No scans to hand?</p>
      {/* Not disabled while it works, because that would drop the keyboard focus. */}
      <button
        type="button"
        className="link-button"
        aria-disabled={isAdding}
        onClick={() => !isAdding && void add()}
      >
        Use the sample patient
      </button>
      <output>{isAdding && 'Adding the four scans…'}</output>
      {refusal && (
        <p className="refused" role="alert">
          {refusal}
        </p>
      )}
    </div>
  )
}

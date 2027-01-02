import type { Analysis } from '../api/types.ts'
import { percentOf } from './percentOf.ts'
import { aboutSizeOf } from './sizeOf.ts'

const startSentence = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)

function NothingDetected({ analysis }: { analysis: Analysis }) {
  return (
    <>
      <p>
        <strong>This doesn’t mean the scan is healthy.</strong> A tumor can still be missed.
      </p>
      <p>{analysis.explanation}</p>
      <p>This isn’t a diagnosis. A doctor should always read the scan.</p>
    </>
  )
}

function TumorFound({ analysis }: { analysis: Analysis }) {
  const { confidence, volume_ml: size } = analysis
  return (
    <>
      {/* An uncertain result has no confidence, and its explanation gives the size. */}
      {confidence !== null && size !== null && (
        <p>
          {startSentence(percentOf(confidence))} confident. {startSentence(aboutSizeOf(size))} in
          size.
        </p>
      )}
      <p>{analysis.explanation}</p>
      <p>This isn’t a diagnosis. A doctor must confirm it with a tissue test.</p>
    </>
  )
}

/** What an analysis found, in words, and which models found it. */
export function ResultText({ analysis }: { analysis: Analysis }) {
  const Words = analysis.result === 'no_tumor_detected' ? NothingDetected : TumorFound
  return (
    <>
      <Words analysis={analysis} />
      <p className="quiet">
        {analysis.is_made_up && 'Made-up values. '}
        Result from release {analysis.release}.
      </p>
    </>
  )
}

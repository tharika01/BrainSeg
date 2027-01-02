/**
 * How sure a model is, in whole percent. Rounding to "100%" would promise a certainty no model has,
 * and "0%" would rule a type out.
 */
export function percentOf(confidence: number): string {
  const percent = Math.round(confidence * 100)
  if (percent >= 100) {
    return 'over 99%'
  }
  return percent < 1 ? 'under 1%' : `${percent}%`
}

/** What to call a release. Only the models for trying the app have a number below zero. */
export const releaseName = (release: number): string =>
  release < 0 ? 'the trial models' : `release ${release}`

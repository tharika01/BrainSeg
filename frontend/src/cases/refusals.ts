import type { RequestFailure } from '../api/send.ts'

const ABOUT_THE_CASE = new Set([
  'not_a_draft',
  'case_is_analyzing',
  'case_has_result',
  'case_not_blank',
  'sample_unavailable',
  'scans_missing',
  'scans_do_not_match',
  'already_analyzed',
  'not_analyzing',
])

/**
 * Whether what was offered no longer applies, usually because the case changed in another tab.
 * The top of the page says so, because the row or button that was used may be about to go.
 */
export const isAboutTheCase = ({ code }: RequestFailure) => ABOUT_THE_CASE.has(code)

const MAYBE_DONE = new Set(['upload_interrupted', 'unreachable', 'storage_unavailable'])

/** Whether the change may have worked after all, with only the reply lost. */
export const mayHaveWorked = ({ code }: RequestFailure) => MAYBE_DONE.has(code)

const HOPELESS = new Set(['case_not_found', 'analysis_not_found', 'invalid_request'])

/** Trying again can't bring back a case or an analysis that is gone, or repair a broken link. */
export const isHopeless = ({ code }: RequestFailure) => HOPELESS.has(code)

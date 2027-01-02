import type { ScanType } from '../api/types.ts'

export interface ScanKind {
  type: ScanType
  name: string
  about: string
}

/** The four rows of a case, in order. */
export const SCAN_TYPES: ScanKind[] = [
  { type: 't1', name: 'T1', about: 'Basic anatomy' },
  { type: 't1_contrast', name: 'T1 with contrast', about: 'Active tumor lights up' },
  { type: 't2', name: 'T2', about: 'Fluid and swelling are bright' },
  { type: 'flair', name: 'FLAIR', about: 'Swelling stands out' },
]

/** "T1, FLAIR", for telling someone which rows we mean. */
export function namesOf(types: ScanType[]): string {
  return SCAN_TYPES.filter(({ type }) => types.includes(type))
    .map(({ name }) => name)
    .join(', ')
}

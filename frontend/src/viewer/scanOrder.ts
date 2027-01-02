import type { ScanType } from '../api/types.ts'
import { SCAN_TYPES } from '../cases/scanTypes.ts'

/** The scans in the order of their buttons. The one that loads first comes first. */
export const SCAN_ORDER: ScanType[] = ['t1_contrast', 't1', 't2', 'flair']

/** What people call a scan. */
export const nameOf = (type: ScanType) => SCAN_TYPES.find((kind) => kind.type === type)?.name ?? ''

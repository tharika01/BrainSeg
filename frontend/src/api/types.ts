// Written by `make api-types` from the API. Don't change it by hand.

export interface Case {
  id: string
  name: string
  status: CaseStatus
  created_at: string
  scans: Array<Scan>
  missing_scans: Array<ScanType>
  scan_problems: Array<ScanProblem>
  can_add_sample: boolean
}

export interface CaseRow {
  id: string
  name: string
  status: CaseStatus
  created_at: string
  scan_count: number
  preview_url: string | null
  current_step: Step | null
  result: Result | null
}

export type CaseStatus = 'draft' | 'analyzing' | 'done' | 'failed' | 'cancelled'

export interface ErrorReply {
  code: string
  message: string
}

export interface Health {
  status: string
}

export interface NewName {
  name: string
}

export interface PageOfCases {
  cases: Array<CaseRow>
  page: number
  page_size: number
  total_cases: number
  total_pages: number
}

export type Result = 'glioblastoma' | 'astrocytoma' | 'oligodendroglioma' | 'uncertain' | 'no_tumor_detected'

export interface Scan {
  id: string
  scan_type: ScanType
  file_name: string
  is_sample: boolean
  added_at: string
  preview_url: string
}

export interface ScanProblem {
  code: 'same_scan_twice' | 'scans_do_not_line_up'
  scan_types: Array<ScanType>
  message: string
}

export type ScanType = 't1' | 't1_contrast' | 't2' | 'flair'

export type Step = 'check_scans' | 'find_tumor' | 'identify_type' | 'explain'

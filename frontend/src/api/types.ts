// Written by `make api-types` from the API. Don't change it by hand.

export interface Analysis {
  id: string
  release: number
  made_up: MadeUp | null
  started_at: string
  finished_at: string | null
  steps: Array<StepProgress>
  service_responding: boolean
  outline_url: string | null
  volume_ml: number | null
  model_answers: Array<ModelAnswer> | null
  result: Result | null
  confidence: number | null
  uncertain_because: UncertainReason | null
  size_limit_ml: number | null
  explanation: string | null
}

export interface Case {
  id: string
  name: string
  status: CaseStatus
  created_at: string
  scans: Array<Scan>
  missing_scans: Array<ScanType>
  scan_problems: Array<ScanProblem>
  can_add_sample: boolean
  analysis: Analysis | null
  previous_analyses: Array<PreviousAnalysis>
  can_rerun: boolean
  can_change_scans: boolean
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
  made_up: MadeUp | null
}

export type CaseStatus = 'draft' | 'analyzing' | 'done' | 'failed' | 'cancelled'

export interface ErrorReply {
  code: string
  message: string
}

export interface Health {
  status: string
}

export type MadeUp = 'everything' | 'type'

export interface ModelAnswer {
  model: 'radiomics' | 'densenet'
  glioblastoma: number
  astrocytoma: number
  oligodendroglioma: number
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

export interface PreviousAnalysis {
  id: string
  release: number
  finished_at: string
  result: Result
}

export type Result = 'glioblastoma' | 'astrocytoma' | 'oligodendroglioma' | 'uncertain' | 'no_tumor_detected'

export interface Scan {
  id: string
  scan_type: ScanType
  file_name: string
  is_sample: boolean
  added_at: string
  preview_url: string
  file_url: string
}

export interface ScanProblem {
  code: 'same_scan_twice' | 'scans_do_not_line_up'
  scan_types: Array<ScanType>
  message: string
}

export type ScanType = 't1' | 't1_contrast' | 't2' | 'flair'

export type Step = 'check_scans' | 'find_tumor' | 'identify_type' | 'explain'

export interface StepProgress {
  step: Step
  status: StepStatus
}

export type StepStatus = 'waiting' | 'running' | 'done' | 'failed' | 'skipped' | 'cancelled'

export type UncertainReason = 'models_disagree' | 'not_sure_enough' | 'too_small'

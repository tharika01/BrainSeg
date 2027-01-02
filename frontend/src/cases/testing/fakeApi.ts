import { vi } from 'vitest'
import type {
  Analysis,
  Case,
  CaseRow,
  ErrorReply,
  PageOfCases,
  Scan,
  ScanType,
  StepStatus,
} from '../../api/types.ts'
import { forgetAllUploads } from '../runningUploads.ts'

/** A case as the API sends it just after New case. */
export const BLANK_CASE: Case = {
  id: '7f3a9c52-4b1e-4c8a-9d27-51e0c6b8a3f4',
  name: 'case-7f3a9c',
  status: 'draft',
  created_at: '2027-01-01T10:15:00Z',
  scans: [],
  missing_scans: ['t1', 't1_contrast', 't2', 'flair'],
  scan_problems: [],
  can_add_sample: false,
  can_change_scans: false,
  analysis: null,
  previous_analyses: [],
  can_rerun: false,
}

/** An analysis as the API sends it, with its four steps in order. */
export const analysisWith = (
  ...statuses: [StepStatus, StepStatus, StepStatus, StepStatus]
): Analysis => ({
  id: 'c41d7a90-2f6e-4b8e-8a53-6d0f9b1e7c22',
  release: 1,
  made_up: null,
  started_at: '2027-01-02T09:30:00Z',
  finished_at: null,
  steps: [
    { step: 'check_scans', status: statuses[0] },
    { step: 'find_tumor', status: statuses[1] },
    { step: 'identify_type', status: statuses[2] },
    { step: 'explain', status: statuses[3] },
  ],
  service_responding: true,
  outline_url: null,
  volume_ml: null,
  model_answers: null,
  result: null,
  confidence: null,
  uncertain_because: null,
  size_limit_ml: null,
  explanation: null,
})

export const ROW: CaseRow = {
  id: BLANK_CASE.id,
  name: BLANK_CASE.name,
  status: 'draft',
  created_at: BLANK_CASE.created_at,
  scan_count: 0,
  preview_url: null,
  current_step: null,
  result: null,
  made_up: null,
}

export function listOf(cases: CaseRow[], changes: Partial<PageOfCases> = {}): PageOfCases {
  const total = cases.length
  return {
    cases,
    page: 1,
    page_size: 10,
    total_cases: total,
    total_pages: Math.ceil(total / 10),
    ...changes,
  }
}

export const reply = (status: number, body: unknown) =>
  Promise.resolve(new Response(status === 204 ? null : JSON.stringify(body), { status }))

export const refuse = (status: number, code: string, message: string) => {
  const body: ErrorReply = { code, message }
  return reply(status, body)
}

/** What the browser does when nothing answers at all. */
export const rejectAsOffline = () => Promise.reject<Response>(new TypeError('Failed to fetch'))

/** A reply that arrives only when the test says so, to look at the page while it waits. */
export function replyLater() {
  const waiting: { resolve?: (response: Response) => void } = {}
  const promise = new Promise<Response>((resolve) => {
    waiting.resolve = resolve
  })
  return { promise, answer: (response: Response) => waiting.resolve?.(response) }
}

/** Stand in for the API: each test says what every request returns. */
export function fakeApi() {
  const api = vi.fn<(path: string, options?: RequestInit) => Promise<Response>>()
  vi.stubGlobal('fetch', api)
  return api
}

function show(this: HTMLDialogElement) {
  this.open = true
}

function hide(this: HTMLDialogElement) {
  this.open = false
}

/** Press Escape in an open dialog, as the browser reports it. Returns whether it was refused. */
export function pressEscape(dialog: HTMLElement) {
  return !dialog.dispatchEvent(new Event('cancel', { cancelable: true }))
}

/** jsdom draws no dialogs, so this does the one thing the tests need: show and hide them. */
export function letDialogsOpen() {
  HTMLDialogElement.prototype.showModal = show
  HTMLDialogElement.prototype.close = hide
}

/** A saved scan as the API sends it. */
export const scanOf = (type: ScanType, version = 'first'): Scan => ({
  id: `${type}-${version}`,
  scan_type: type,
  file_name: `${BLANK_CASE.name}_${type}.nii.gz`,
  is_sample: false,
  added_at: '2027-01-01T10:16:00Z',
  preview_url: `/api/cases/${BLANK_CASE.id}/scans/${type}/preview?v=${type}-${version}`,
  file_url: `/api/cases/${BLANK_CASE.id}/scans/${type}?v=${type}-${version}`,
})

/** The made-up case with these scans in it. */
export function caseWith(...types: ScanType[]): Case {
  return {
    ...BLANK_CASE,
    scans: types.map((type) => scanOf(type)),
    missing_scans: BLANK_CASE.missing_scans.filter((type) => !types.includes(type)),
  }
}

/** A draft that only needs Start to be pressed. */
export const READY_CASE = caseWith('t1', 't1_contrast', 't2', 'flair')

/** The same case just after Start, with nothing running yet. */
export const WAITING_CASE: Case = {
  ...READY_CASE,
  status: 'analyzing',
  analysis: analysisWith('waiting', 'waiting', 'waiting', 'waiting'),
}

/** One upload the page started. The test decides how it goes. */
export class FakeUpload extends EventTarget {
  readonly upload = new EventTarget()
  readonly headers: Record<string, string> = {}
  address = ''
  body: unknown = undefined
  status = 0
  responseText = ''

  open(method: string, path: string) {
    this.address = `${method} ${path}`
  }

  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }

  send(body: unknown) {
    this.body = body
  }

  /** So much of the file has gone, out of 1000 bytes. */
  sent(loaded: number) {
    this.upload.dispatchEvent(new ProgressEvent('progress', { loaded, total: 1000 }))
  }

  answer(status: number, body: unknown) {
    this.status = status
    this.responseText = typeof body === 'string' ? body : JSON.stringify(body)
    this.end('load')
  }

  private end(how: string) {
    this.dispatchEvent(new Event(how))
    this.dispatchEvent(new Event('loadend'))
  }

  abort() {
    this.end('abort')
  }

  loseConnection() {
    this.end('error')
  }
}

/** Collect every upload the page starts instead of sending it. */
export function fakeUploads() {
  const uploads: FakeUpload[] = []
  forgetAllUploads()
  class Collected extends FakeUpload {
    constructor() {
      super()
      uploads.push(this)
    }
  }
  vi.stubGlobal('XMLHttpRequest', Collected)
  return uploads
}

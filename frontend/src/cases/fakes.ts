import { vi } from 'vitest'
import type { Case, CaseList, CaseRow, ErrorReply } from '../api/types.ts'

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
}

export const ROW: CaseRow = {
  id: BLANK_CASE.id,
  name: BLANK_CASE.name,
  status: 'draft',
  created_at: BLANK_CASE.created_at,
  scan_count: 0,
  preview_url: null,
  current_step: null,
  result: null,
}

export function listOf(cases: CaseRow[], changes: Partial<CaseList> = {}): CaseList {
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
  Promise.resolve(new Response(JSON.stringify(body), { status }))

export const refuse = (status: number, code: string, message: string) => {
  const body: ErrorReply = { code, message }
  return reply(status, body)
}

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

/** jsdom draws no dialogs, so this does the one thing the tests need: show and hide them. */
export function letDialogsOpen() {
  HTMLDialogElement.prototype.showModal = show
  HTMLDialogElement.prototype.close = hide
}

import { vi } from 'vitest'
import type { Case, ErrorReply } from '../api/types.ts'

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

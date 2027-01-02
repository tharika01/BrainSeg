import type { ErrorReply } from './types.ts'

const UNREACHABLE: ErrorReply = {
  code: 'unreachable',
  message: 'We couldn’t reach BrainSeg. Check your connection, then try again.',
}

/** A request that didn’t work, with a message to show the person. */
export class RequestFailure extends Error {
  readonly code: string

  constructor({ code, message }: ErrorReply) {
    super(message)
    this.code = code
  }
}

/** Whether a reply is an error in the shape every API shares. */
export function isErrorReply(reply: unknown): reply is ErrorReply {
  return typeof reply === 'object' && reply !== null && 'code' in reply && 'message' in reply
}

/** Read the reason from a reply. Anything not in our shape came from something in between. */
export function failureFrom(reply: unknown): RequestFailure {
  return new RequestFailure(isErrorReply(reply) ? reply : UNREACHABLE)
}

interface Options {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  /** Sent as JSON. */
  body?: object
  signal?: AbortSignal
}

/** Ask the API for something. Every problem comes back as a RequestFailure. */
export async function send<Reply>(path: string, options: Options = {}): Promise<Reply> {
  const { body, ...rest } = options
  const json = { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }
  const response = await fetch(path, body ? { ...rest, ...json } : rest).catch((error: unknown) => {
    // We stopped it ourselves, so there is nothing to tell the person.
    if (options.signal?.aborted) {
      throw error
    }
    throw failureFrom(null)
  })
  // 204 means it worked and there is nothing to send back.
  const reply: unknown =
    response.status === 204 ? undefined : await response.json().catch(() => null)
  if (!response.ok || reply === null) {
    throw failureFrom(reply)
  }
  // The types are generated from the API, and a test keeps them the same.
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- see above
  return reply as Reply
}

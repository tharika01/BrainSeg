import { act } from '@testing-library/react'
import { vi } from 'vitest'

const MOMENT_MS = 100

/** Let this much time pass in short moments, so the page can draw and start new timers between. */
export async function pass(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms % MOMENT_MS))
  for (let left = ms - (ms % MOMENT_MS); left > 0; left -= MOMENT_MS) {
    // oxlint-disable-next-line no-await-in-loop -- time passes one moment after another
    await act(() => vi.advanceTimersByTimeAsync(MOMENT_MS))
  }
}

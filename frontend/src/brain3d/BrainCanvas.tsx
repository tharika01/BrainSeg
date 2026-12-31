import { useEffect, useEffectEvent, useRef } from 'react'
import type { SampleScan } from '../scan/sampleScan.ts'
import { type BrainRenderer, startBrain } from './brainRenderer.ts'
import type { BrainView } from './view.ts'

interface BrainCanvasProps {
  scan: SampleScan
  view: BrainView
  /** Called when this device can't draw the brain, or stops being able to. */
  onUnavailable: () => void
}

const RADIANS_PER_PIXEL = 0.008
const KEY_TURN = 0.15

// Sideways and upwards turn for each key.
const KEYS = new Map([
  ['ArrowLeft', [KEY_TURN, 0]],
  ['ArrowRight', [-KEY_TURN, 0]],
  ['ArrowUp', [0, -KEY_TURN]],
  ['ArrowDown', [0, KEY_TURN]],
])

/** A 3D brain that turns by dragging or with the arrow keys. */
export function BrainCanvas({ scan, view, onUnavailable }: BrainCanvasProps) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const brain = useRef<BrainRenderer>(undefined)
  const dragFrom = useRef<[number, number]>(undefined)
  const firstView = useEffectEvent(() => view)
  const giveUp = useEffectEvent(onUnavailable)

  useEffect(() => {
    const element = canvas.current
    if (!element) {
      return undefined
    }
    const lost = () => giveUp()
    const started = startBrain(element, scan, firstView())
    if (!started) {
      giveUp()
      return undefined
    }
    brain.current = started
    // The system can take the graphics chip away, for example after sleep.
    element.addEventListener('webglcontextlost', lost)
    return () => {
      element.removeEventListener('webglcontextlost', lost)
      started.stop()
      brain.current = undefined
    }
  }, [scan])

  useEffect(() => brain.current?.show(view), [view])

  return (
    <canvas
      ref={canvas}
      className="brain"
      // oxlint-disable-next-line jsx-a11y/no-interactive-element-to-noninteractive-role -- "application" is the role that lets screen readers pass the arrow keys on
      role="application"
      aria-label="3D brain built from a real MRI scan. Turn it with the arrow keys."
      tabIndex={0}
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture(event.pointerId)
        dragFrom.current = [event.clientX, event.clientY]
      }}
      onPointerMove={(event) => {
        if (dragFrom.current) {
          const [x, y] = dragFrom.current
          brain.current?.turn(
            (x - event.clientX) * RADIANS_PER_PIXEL,
            (event.clientY - y) * RADIANS_PER_PIXEL,
          )
          dragFrom.current = [event.clientX, event.clientY]
        }
      }}
      onLostPointerCapture={() => (dragFrom.current = undefined)}
      onKeyDown={(event) => {
        const [sideways, upwards] = KEYS.get(event.key) ?? []
        if (sideways !== undefined && upwards !== undefined) {
          event.preventDefault()
          brain.current?.turn(sideways, upwards)
        }
      }}
    />
  )
}

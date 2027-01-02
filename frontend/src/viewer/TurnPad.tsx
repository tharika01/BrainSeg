import { useRef } from 'react'

const DEGREES_PER_PIXEL = 0.8
const KEY_DEGREES = 10

// Sideways and upwards turn for each key.
const KEYS = new Map([
  ['ArrowLeft', [-KEY_DEGREES, 0]],
  ['ArrowRight', [KEY_DEGREES, 0]],
  ['ArrowUp', [0, KEY_DEGREES]],
  ['ArrowDown', [0, -KEY_DEGREES]],
])

interface Props {
  onTurn: (sideways: number, upwards: number) => void
}

/** Lies over the 3D view and turns it, by dragging or with the arrow keys. */
export function TurnPad({ onTurn }: Props) {
  const dragFrom = useRef<[number, number]>(undefined)
  const stop = () => {
    dragFrom.current = undefined
  }
  return (
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- "application" is the role for an area with its own keys
    <div
      className="one-view large turn-pad"
      role="application"
      aria-label="3D view of the head. Turn it with the arrow keys."
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- "application" is the role that lets screen readers pass the arrow keys on
      tabIndex={0}
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture(event.pointerId)
        dragFrom.current = [event.clientX, event.clientY]
      }}
      onPointerMove={(event) => {
        if (dragFrom.current) {
          const [x, y] = dragFrom.current
          dragFrom.current = [event.clientX, event.clientY]
          onTurn((event.clientX - x) * DEGREES_PER_PIXEL, (event.clientY - y) * DEGREES_PER_PIXEL)
        }
      }}
      onPointerUp={stop}
      onPointerCancel={stop}
      onKeyDown={(event) => {
        const [sideways, upwards] = KEYS.get(event.key) ?? []
        if (sideways !== undefined && upwards !== undefined) {
          event.preventDefault()
          onTurn(sideways, upwards)
        }
      }}
    >
      <span>In 3D. Drag to turn</span>
    </div>
  )
}

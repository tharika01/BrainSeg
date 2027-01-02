import {
  type KeyboardEvent,
  type ReactNode,
  type SyntheticEvent,
  useId,
  useLayoutEffect,
  useRef,
} from 'react'
import './dialog.css'

interface Props {
  title: string
  /** While a change is being saved it can't be taken back, so the box has to stay. */
  isBusy: boolean
  onClose: () => void
  children: ReactNode
}

/** A box over the page. The browser keeps focus inside, and Escape closes it. */
export function Dialog({ title, isBusy, onClose, children }: Props) {
  const box = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useLayoutEffect(() => {
    const dialog = box.current
    dialog?.showModal()
    // Closing it before it leaves the page returns focus to the button that opened it.
    return () => dialog?.close()
  }, [])

  const cancel = (event: SyntheticEvent) => {
    if (isBusy) {
      event.preventDefault()
    } else {
      onClose()
    }
  }
  const ignoreEscape = (event: KeyboardEvent) => {
    // Browsers let a second Escape through even when the first was refused, so stop the key too.
    if (isBusy && event.key === 'Escape') {
      event.preventDefault()
    }
  }

  return (
    <dialog
      ref={box}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={cancel}
      onKeyDown={ignoreEscape}
    >
      <h2 id={titleId}>{title}</h2>
      {children}
    </dialog>
  )
}

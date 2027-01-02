import { type ChangeEvent, useRef } from 'react'

interface Props {
  name: string
  isFilled: boolean
  isUploading: boolean
  isRemoving: boolean
  onChoose: (file: File) => void
  onStop: () => void
  onRemove: () => void
}

/** What the row's main button does now, in the words on it and the words read aloud. */
function mainButton(
  name: string,
  { isFilled, isUploading }: Pick<Props, 'isFilled' | 'isUploading'>,
) {
  if (isUploading) {
    return { label: 'Stop', spoken: `Stop the ${name} upload`, isMain: false }
  }
  if (isFilled) {
    return { label: 'Replace', spoken: `Replace ${name}`, isMain: false }
  }
  return { label: 'Choose file', spoken: `Choose file for ${name}`, isMain: true }
}

/** What can be done with one row: Choose file, then Stop, then Replace and Remove. */
export function SlotButtons(props: Props) {
  const { name, isFilled, isUploading, isRemoving, onChoose, onStop, onRemove } = props
  const input = useRef<HTMLInputElement>(null)
  const main = useRef<HTMLButtonElement>(null)

  const choose = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const file = target.files?.[0]
    // Forget it, so choosing the same file again, perhaps after fixing it, still counts.
    target.value = ''
    if (file) {
      onChoose(file)
    }
  }
  const remove = () => {
    // This button is about to go. Without this, someone using a keyboard would lose their place.
    main.current?.focus()
    onRemove()
  }
  const { label, spoken, isMain } = mainButton(name, { isFilled, isUploading })

  return (
    <div className="scan-buttons">
      <input
        ref={input}
        type="file"
        accept=".nii,.gz"
        hidden
        aria-label={`${name} file`}
        onChange={choose}
      />
      {/* One button throughout, so it keeps the focus as its job changes. */}
      <button
        ref={main}
        type="button"
        className={isMain ? 'button main-button' : 'link-button'}
        aria-label={spoken}
        onClick={isUploading ? onStop : () => input.current?.click()}
      >
        {label}
      </button>
      {isFilled && !isUploading && (
        <button
          type="button"
          className="link-button"
          aria-label={`Remove ${name}`}
          disabled={isRemoving}
          onClick={remove}
        >
          Remove
        </button>
      )}
    </div>
  )
}

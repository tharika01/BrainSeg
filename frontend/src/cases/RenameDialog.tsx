import { type FormEvent, useEffect, useRef, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case, NewName } from '../api/types.ts'
import { Dialog } from './Dialog.tsx'

interface Props {
  shownCase: Pick<Case, 'id' | 'name'>
  onRenamed: (renamed: Case) => void
  onRefused: (reason: RequestFailure) => Promise<void>
  onClose: () => void
}

const ABOUT_THE_NAME = new Set(['name_empty', 'name_too_long'])

/** Saving a new name, and what went wrong if it didn't work. */
function useRename({ shownCase, onRenamed, onRefused, onClose }: Props) {
  const [isSaving, setIsSaving] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()

  const explain = (reason: RequestFailure | undefined) => {
    if (reason?.code === 'case_not_found') {
      // Deleted in another tab. The page says so, and leads back to Cases.
      onClose()
      void onRefused(reason)
    } else {
      setFailure(reason)
      setIsSaving(false)
    }
  }
  const save = async (name: string) => {
    setIsSaving(true)
    setFailure(undefined)
    try {
      const body: NewName = { name }
      onRenamed(await send<Case>(`/api/cases/${shownCase.id}`, { method: 'PATCH', body }))
      onClose()
    } catch (error) {
      explain(error instanceof RequestFailure ? error : undefined)
    }
  }
  return { save, isSaving, failure }
}

/** Ask for a new name. The API decides whether it will do, so the limits live in one place. */
export function RenameDialog(props: Props) {
  const { shownCase, onClose } = props
  const [name, setName] = useState(shownCase.name)
  const { save, isSaving, failure } = useRename(props)
  const nameBox = useRef<HTMLInputElement>(null)

  // Saving turned the button off, which dropped the focus. The name is what to change next.
  useEffect(() => {
    if (failure) {
      nameBox.current?.focus()
    }
  }, [failure])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    void save(name)
  }

  return (
    <Dialog title="Rename this case" isBusy={isSaving} onClose={onClose}>
      <form onSubmit={submit}>
        <label htmlFor="case-name">Case name</label>
        <input
          ref={nameBox}
          id="case-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          autoComplete="off"
          aria-invalid={failure !== undefined && ABOUT_THE_NAME.has(failure.code)}
          aria-describedby="name-help name-refused"
        />
        <p id="name-help" className="help">
          Please don’t use a patient’s real name. 80 characters or fewer.
        </p>
        <p id="name-refused" className="refused" role="alert">
          {failure?.message}
        </p>
        <div className="dialog-buttons">
          <button type="submit" className="button main-button" disabled={isSaving}>
            {isSaving ? 'Saving…' : 'Save name'}
          </button>
          <button type="button" className="button" disabled={isSaving} onClick={onClose}>
            Keep the old name
          </button>
        </div>
      </form>
    </Dialog>
  )
}

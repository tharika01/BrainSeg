import { type FormEvent, useState } from 'react'
import { RequestFailure, send } from '../api/send.ts'
import type { Case, NewName } from '../api/types.ts'
import { Dialog } from './Dialog.tsx'

interface Props {
  shown: Case
  onRenamed: (renamed: Case) => void
  onClose: () => void
}

/** Ask for a new name. The API decides whether it will do, so the limits live in one place. */
export function RenameDialog({ shown, onRenamed, onClose }: Props) {
  const [name, setName] = useState(shown.name)
  const [saving, setSaving] = useState(false)
  const [failure, setFailure] = useState<RequestFailure>()

  const save = async () => {
    setSaving(true)
    try {
      const body: NewName = { name }
      onRenamed(await send<Case>(`/api/cases/${shown.id}`, { method: 'PATCH', body }))
      onClose()
    } catch (error) {
      setFailure(error instanceof RequestFailure ? error : undefined)
      setSaving(false)
    }
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    void save()
  }

  return (
    <Dialog title="Rename this case" onClose={onClose}>
      <form onSubmit={submit}>
        <label htmlFor="case-name">Case name</label>
        <input
          id="case-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          autoComplete="off"
          aria-invalid={failure !== undefined}
          aria-describedby="name-help name-refused"
        />
        <p id="name-help" className="help">
          Please don’t use a patient’s real name. 80 characters or fewer.
        </p>
        <p id="name-refused" className="refused" role="alert">
          {failure?.message}
        </p>
        <div className="dialog-buttons">
          <button type="submit" className="button main-button" disabled={saving}>
            {saving ? 'Saving…' : 'Save name'}
          </button>
          <button type="button" className="button" onClick={onClose}>
            Keep the old name
          </button>
        </div>
      </form>
    </Dialog>
  )
}

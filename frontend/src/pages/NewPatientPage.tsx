import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { createPatient } from '../api'

export default function NewPatientPage() {
  const navigate = useNavigate()
  const [notes, setNotes] = useState('')
  const [error, setError] = useState<string | null>(null)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    try {
      const { id } = await createPatient(notes)
      navigate(`/patients/${id}`)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="narrow">
      <h1>Frontline Intake</h1>
      <h2>New patient</h2>
      <form onSubmit={onSubmit}>
        <label>
          Presenting notes
          <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={5} required />
        </label>
        <button type="submit">Create patient</button>
      </form>
      {error && <p className="error">{error}</p>}
    </div>
  )
}

import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  getPatient,
  retryPatient,
  submitFollowUpAnswers,
  type FollowUp,
  type Patient,
} from '../api'
import ComparativeDiagnosis from '../components/ComparativeDiagnosis'
import DiagnosisAssessment from '../components/DiagnosisAssessment'
import FollowUpCart from '../components/FollowUpCart'
import { FollowUpContext, followUpKey } from '../components/FollowUpContext'
import { loadFollowUps, storeFollowUps } from '../followUpStorage'
import { HighlightContext, type Range } from '../components/HighlightContext'
import HighlightedNotes from '../components/HighlightedNotes'
import ProcessModal from '../components/ProcessModal'
import PreliminaryDiagnosis from '../components/PreliminaryDiagnosis'
import SymptomCard from '../components/SymptomCard'

export default function PatientDetailPage() {
  const { id } = useParams()
  const [patient, setPatient] = useState<Patient | null>(null)
  const [error, setError] = useState<string | null>(null)

  const [retrying, setRetrying] = useState(false)
  const [highlight, setHighlight] = useState<Range[]>([])
  const [showProcess, setShowProcess] = useState(false)
  const [followUps, setFollowUps] = useState<FollowUp[]>([])
  const followUpsRef = useRef<FollowUp[]>([])

  // First run: nothing to show yet. Recomputing: the results are being updated with the doctor's
  // answers. Both show a loading message instead of results.
  const inProgress = patient?.status === 'pending' || patient?.status === 'processing'
  const recomputing = patient?.status === 'recomputing'

  // The ticked questions are kept in this browser (localStorage), per patient.
  useEffect(() => {
    const stored = loadFollowUps(Number(id))
    followUpsRef.current = stored
    setFollowUps(stored)
  }, [id])

  // Each ticked question also carries its saved answer, if the doctor has submitted one.
  const answers = useMemo(
    () => new Map((patient?.followup_questions ?? []).map((item) => [followUpKey(item), item.answer])),
    [patient],
  )
  const selected = useMemo(
    () => followUps.map((item) => ({ ...item, answer: answers.get(followUpKey(item)) })),
    [followUps, answers],
  )

  // Save the doctor's answers on the server.
  async function submitAnswers(entries: { item: FollowUp; text: string }[]) {
    await submitFollowUpAnswers(
      Number(id),
      entries.map(({ item, text }) => ({ question: item.question, source: item.source, text })),
    )
    // Submitting can start a recompute, so pick up the new status (and keep polling while it runs).
    setPatient(await getPatient(Number(id)))
  }

  function commitFollowUps(next: FollowUp[]) {
    followUpsRef.current = next
    setFollowUps(next)
    storeFollowUps(Number(id), next)
  }

  useEffect(() => {
    setPatient(null)
    setError(null)
    getPatient(Number(id))
      .then(setPatient)
      .catch((e: Error) => setError(e.message))
  }, [id])

  // Processing happens in the background, so keep refreshing until it finishes.
  useEffect(() => {
    if (!inProgress && !recomputing) return
    const timer = setInterval(() => {
      getPatient(Number(id)).then(setPatient).catch(() => {})
    }, 2000)
    return () => clearInterval(timer)
  }, [id, inProgress, recomputing])

  async function onRetry() {
    setRetrying(true)
    setError(null)
    try {
      setPatient(await retryPatient(Number(id)))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setRetrying(false)
    }
  }

  return (
    <FollowUpContext.Provider
      value={{
        selected,
        canSubmit: patient?.status === 'processed',
        submitAnswers,
        toggle: (item) => {
          const key = followUpKey(item)
          commitFollowUps(
            followUpsRef.current.some((existing) => followUpKey(existing) === key)
              ? followUpsRef.current.filter((existing) => followUpKey(existing) !== key)
              : [...followUpsRef.current, item],
          )
        },
        clear: () => commitFollowUps([]),
      }}
    >
    <HighlightContext.Provider value={{ notes: patient?.presenting_notes ?? '', setHighlight }}>
    <div className="layout">
      <aside className="sidebar">
        <h1>
          Patient {id}
          {patient && <span className={`status status-${patient.status}`}>{patient.status}</span>}
        </h1>
        {error && <p className="error">{error}</p>}
        {!patient && !error && <p>Loading…</p>}
        {patient && (
          <>
            <h2>Presenting notes</h2>
            <p className="notes">
              <HighlightedNotes notes={patient.presenting_notes} ranges={highlight} />
            </p>
            <div className="actions">
              <button type="button" onClick={onRetry} disabled={retrying || patient.status === 'processing' || recomputing}>
                Retry
              </button>
              <button type="button" onClick={() => setShowProcess(true)}>
                Flow
              </button>
              <Link to="/" className="button">
                New patient
              </Link>
            </div>
            <p className="created">Created {new Date(patient.created_at).toLocaleString()}</p>
          </>
        )}
      </aside>
      <div className="content">
        {inProgress || recomputing ? (
          <div className="loading" role="status" aria-live="polite">
            <div className="spinner" aria-hidden="true" />
            {recomputing ? (
              <>
                <p>Recomputing with your answers…</p>
                <p className="loading-note">
                  The affected diagnoses are being assessed again. The updated results will appear here when it's done.
                </p>
              </>
            ) : (
              <>
                <p>Analyzing the presenting notes…</p>
                <p className="loading-note">This can take a few minutes. The results will appear here when it's done.</p>
              </>
            )}
          </div>
        ) : (
          <>
          {patient?.comparative_diagnosis && (
            <section>
              <h2>Comparative diagnosis</h2>
              <ComparativeDiagnosis data={patient.comparative_diagnosis} />
            </section>
          )}
          {patient && patient.preliminary_diagnosis !== null && (
            <section>
              <h2>Diagnosis assessment</h2>
              {patient.criterion_assessments === null ? (
                <em>{inProgress ? 'Assessing criteria…' : 'Not available'}</em>
              ) : (
                <>
                  <DiagnosisAssessment
                    criteria={patient.criterion_assessments}
                    synthesis={patient.diagnostic_synthesis}
                    preliminary={patient.preliminary_diagnosis}
                    inProgress={inProgress}
                  />
                  {inProgress && <em>Still working on remaining diagnoses…</em>}
                </>
              )}
            </section>
          )}
          {patient && (
            <section>
              <h2>Symptoms</h2>
              {patient.symptoms === null ? (
                <em>{inProgress ? 'Extracting…' : 'Not available'}</em>
              ) : patient.symptoms.length === 0 ? (
                <em>None identified</em>
              ) : patient.symptom_details === null ? (
                <>
                  <ul>
                    {patient.symptoms.map((symptom) => (
                      <li key={symptom}>{symptom}</li>
                    ))}
                  </ul>
                  <em>{inProgress ? 'Analyzing details…' : 'Details not available'}</em>
                </>
              ) : (
                patient.symptom_details.map((details) => (
                  <SymptomCard key={details.symptom} details={details} />
                ))
              )}
            </section>
          )}
          {patient && patient.symptom_details !== null && (
            <section>
              <h2>Preliminary diagnosis</h2>
              {patient.preliminary_diagnosis === null ? (
                <em>{inProgress ? 'Assessing…' : 'Not available'}</em>
              ) : (
                <PreliminaryDiagnosis data={patient.preliminary_diagnosis} />
              )}
            </section>
          )}
          </>
        )}
      </div>
    </div>
    </HighlightContext.Provider>
    <FollowUpCart />
    {showProcess && patient && <ProcessModal patient={patient} onClose={() => setShowProcess(false)} />}
    </FollowUpContext.Provider>
  )
}

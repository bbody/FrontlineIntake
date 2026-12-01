import { useEffect, useId, useMemo, useState } from 'react'
import type { Patient } from '../api'
import { DIAGNOSIS_THRESHOLD } from '../constants'

// Mermaid labels are plain text here, so escape anything that could be read as syntax.
const esc = (text: string) =>
  text.replace(/"/g, '#quot;').replace(/</g, '#lt;').replace(/>/g, '#gt;').replace(/[[\](){}]/g, ' ')

const MAX_BOXES = 8

interface Box {
  text: string // already escaped
  to: string // node this box leads to
}

// One box per item (capped), each linked from `from`.
function fanOut(prefix: string, from: string, boxes: Box[], edgeLabel = ''): string {
  const shown = boxes.slice(0, MAX_BOXES)
  const lines = shown.map((box, i) => {
    const link = i === 0 && edgeLabel ? ` -- "${edgeLabel}" --> ` : ' --> '
    return `  ${prefix}${i}["${box.text}"]\n  ${from}${link}${prefix}${i}\n  ${prefix}${i} --> ${box.to}`
  })
  if (boxes.length > MAX_BOXES) {
    const target = boxes[MAX_BOXES].to
    lines.push(`  ${prefix}More["+ ${boxes.length - MAX_BOXES} more"]\n  ${from} --> ${prefix}More\n  ${prefix}More --> ${target}`)
  }
  return lines.join('\n')
}

// The steps, top to bottom, filled in with what happened for this patient.
function buildDiagram(patient: Patient): string {
  const symptoms = patient.symptoms
  const probabilities = patient.preliminary_diagnosis?.diagnosis_probabilities ?? null
  const considered = probabilities?.filter((d) => (d.probability ?? 0) >= DIAGNOSIS_THRESHOLD) ?? null
  const assessed = patient.criterion_assessments ? Object.keys(patient.criterion_assessments) : null
  const noTable = (diagnosis: string) => assessed !== null && !assessed.includes(diagnosis)
  // Set aside: below the threshold, plus considered diagnoses that have no criteria table.
  const setAside =
    probabilities && considered
      ? probabilities.length - considered.length + considered.filter((d) => noTable(d.diagnosis)).length
      : null
  const threshold = `${Math.round(DIAGNOSIS_THRESHOLD * 100)}%`

  const symptomBoxes =
    symptoms && symptoms.length > 0
      ? fanOut(
          'sym',
          'symptoms',
          symptoms.map((symptom) => ({ text: `<b>Analyze symptom</b><br/>${esc(symptom)}`, to: 'prelim' })),
        )
      : `  symptoms --> noSymptoms["${symptoms === null ? 'Not done yet' : 'None found'}"]\n  noSymptoms --> prelim`

  // Each considered diagnosis gets its own chain. One with no criteria table is set aside
  // once the criteria step has run.
  const chain = (name: string, probability: number | null, i: number) => {
    // Each arrow into a diagnosis is labeled with its confidence.
    const edge = probability === null ? ' --> ' : ` -- "${Math.round(probability * 100)}%" --> `
    if (noTable(name)) {
      return [
        `  dx${i}a["<b>Check all diagnostic criteria</b><br/>${esc(name)}<br/>(no criteria table)"]`,
        `  filter${edge}dx${i}a`,
        `  dx${i}a --> aside`,
      ].join('\n')
    }
    return [
      `  dx${i}a["<b>Check all diagnostic criteria</b><br/>${esc(name)}"]`,
      `  filter${edge}dx${i}a`,
      `  dx${i}a --> dx${i}b`,
      `  dx${i}b["<b>Requirements met evaluation</b><br/>${esc(name)}"]`,
      `  dx${i}b --> dx${i}c`,
      `  dx${i}c["<b>Summarize findings</b><br/>${esc(name)}"]`,
      `  dx${i}c --> results`,
    ].join('\n')
  }

  const consideredBoxes =
    considered === null
      ? `  filter -- yes --> notYet["Not done yet"]\n  notYet --> results`
      : considered.length === 0
        ? `  filter -- yes --> none["None reached the threshold"]\n  none --> results`
        : [
            ...considered.slice(0, MAX_BOXES).map((d, i) => chain(d.diagnosis, d.probability, i)),
            ...(considered.length > MAX_BOXES
              ? [`  filter --> more["+ ${considered.length - MAX_BOXES} more"]\n  more --> results`]
              : []),
          ].join('\n')

  return `flowchart TD
  notes["<b>Presenting notes</b>"]
  notes --> symptoms
  symptoms["<b>Extract symptoms</b>"]
${symptomBoxes}
  prelim["<b>Preliminary diagnosis</b><br/>score every possible diagnosis"]
  prelim --> filter{"Probability<br/>${threshold} or more?"}
${consideredBoxes}
  filter -- No --> aside["<b>Set aside</b><br/>${setAside === null ? '' : `${setAside} ${setAside === 1 ? 'diagnosis' : 'diagnoses'}`}"]
  aside --> results
  results["<b>Cross-diagnosis analysis</b><br/>compare the diagnoses against each other"]
`
}

let counter = 0

export default function ProcessModal({ patient, onClose }: { patient: Patient; onClose: () => void }) {
  const diagram = useMemo(() => buildDiagram(patient), [patient])
  const id = useId().replace(/:/g, '')
  const [svg, setSvg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Mermaid is large, so load it only when the modal opens.
  useEffect(() => {
    let cancelled = false
    import('mermaid')
      .then(async ({ default: mermaid }) => {
        const dark = window.matchMedia('(prefers-color-scheme: dark)').matches
        mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'default', securityLevel: 'strict' })
        const { svg } = await mermaid.render(`process-${id}-${counter++}`, diagram)
        if (!cancelled) setSvg(svg)
      })
      .catch((e: Error) => {
        if (!cancelled) setError(e.message)
      })
    return () => {
      cancelled = true
    }
  }, [id, diagram])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label="How this was processed"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <h3>How this was processed</h3>
          <button type="button" className="cart-close" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        <div className="modal-body">
          {error && <p className="error">Could not draw the diagram: {error}</p>}
          {!svg && !error && <p>Loading diagram…</p>}
          {svg && <div className="diagram" dangerouslySetInnerHTML={{ __html: svg }} />}
        </div>
      </div>
    </div>
  )
}

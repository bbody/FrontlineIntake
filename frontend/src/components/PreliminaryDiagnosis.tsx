import type { PreliminaryDiagnosis as Data } from '../api'
import { DIAGNOSIS_THRESHOLD as THRESHOLD } from '../constants'


// Shown above the results table. Edit this text to change the explanation.
const EXPLANATION =
  'The preliminary diagnosis is a first screen, not a diagnosis. For each possible diagnosis, the model is asked ' +
  'whether it is a plausible possibility that warrants further investigation, based on the presenting notes and ' +
  'the symptom analysis. Diagnoses at or above the threshold are considered and go on to the detailed criteria ' +
  'assessment.'

const percent = (p: number | null) => (p === null ? 'n/a' : `${Math.round(p * 100)}%`)

export default function PreliminaryDiagnosis({ data }: { data: Data }) {
  const rows = data.diagnosis_probabilities.map((item) => ({
    ...item,
    considered: (item.probability ?? 0) >= THRESHOLD,
  }))
  const consideredCount = rows.filter((row) => row.considered).length

  return (
    <details className="card diagnosis">
      <summary className="card-header">
        <h3>Results</h3>
        <span className="count">
          {consideredCount} of {rows.length} considered
        </span>
      </summary>
      <div className="card-body">
        <p>{EXPLANATION}</p>
        <div className="table-scroll">
          <table className="rules">
            <thead>
              <tr>
                <th scope="col" className="left">
                  Diagnosis
                </th>
                <th scope="col">Probability</th>
                <th scope="col" title={`Probability of ${percent(THRESHOLD)} or more`}>
                  Considered
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.diagnosis}>
                  <th scope="row" className="left">
                    {row.diagnosis}
                  </th>
                  <td>{percent(row.probability)}</td>
                  <td
                    className={`result ${row.considered ? 'result-supported' : 'result-contradictory'}`}
                    title={row.considered ? 'Considered' : 'Not considered'}
                  >
                    <span aria-label={row.considered ? 'considered' : 'not considered'}>
                      {row.considered ? '✓' : '✗'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </details>
  )
}

import type { SymptomDetails } from '../api'
import EvidenceList from './EvidenceList'
import MissingInformation from './MissingInformation'

const FIELDS: [keyof SymptomDetails, string][] = [
  ['temporal_characteristics', 'Timing'],
  ['severity', 'Severity'],
  ['context', 'Context'],
  ['functional_impairment', 'Functional impairment'],
]

export default function SymptomCard({ details }: { details: SymptomDetails }) {
  return (
    <details className="card diagnosis">
      <summary className="card-header">
        <h3>{details.symptom}</h3>
      </summary>
      <div className="card-body">
        <p>{details.description}</p>
        <dl className="compact">
          {FIELDS.map(([key, label]) =>
            details[key] ? (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{details[key] as string}</dd>
              </div>
            ) : null,
          )}
        </dl>
        <EvidenceList quotes={details.evidence} ranges={details.evidence_index} />
        <MissingInformation
          items={details.missing_information}
          source={{ stage: 'symptom_details', symptom: details.symptom }}
        />
      </div>
    </details>
  )
}

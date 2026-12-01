import type { DiagnosisCriteria } from '../api'
import EvidenceList from './EvidenceList'
import MissingInformation from './MissingInformation'

const label = (status: string) => status.replace(/_/g, ' ')

export default function CriteriaAssessment({
  data,
  diagnosis,
}: {
  data: DiagnosisCriteria
  diagnosis: string
}) {
  return (
    <>
      {Object.entries(data.criteria).map(([id, criterion]) => (
        <section key={id} className="crit">
          <header className="crit-head">
            <span className="chip">{id}</span>
            <h4>{criterion.criterion_name}</h4>
            <span className={`badge badge-${criterion.assessment}`}>{label(criterion.assessment)}</span>
          </header>
          <div className="crit-body">
            <p>{criterion.clinical_assessment}</p>
            {criterion.temporal_assessment && <p>Timing: {criterion.temporal_assessment}</p>}
            <EvidenceList quotes={criterion.evidence} ranges={criterion.evidence_index} />
            <MissingInformation
              items={criterion.missing_information}
              source={{ stage: 'criteria_assessment', diagnosis, criterion_id: id }}
            />
          </div>
        </section>
      ))}
    </>
  )
}

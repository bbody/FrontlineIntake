import type { DiagnosisCriteria, DiagnosisSynthesis, PreliminaryDiagnosis } from '../api'
import CriteriaAssessment from './CriteriaAssessment'
import DiagnosticSynthesis from './DiagnosticSynthesis'
import Findings from './Findings'

interface Props {
  criteria: Record<string, DiagnosisCriteria>
  synthesis: Record<string, DiagnosisSynthesis> | null
  preliminary: PreliminaryDiagnosis | null
  inProgress: boolean
}

// One card per diagnosis, grouping its synthesis with its criteria assessment.
export default function DiagnosisAssessment({ criteria, synthesis, preliminary, inProgress }: Props) {
  // Most confident diagnosis first, using the preliminary diagnosis probabilities.
  const confidence = new Map(
    (preliminary?.diagnosis_probabilities ?? []).map((item) => [item.diagnosis, item.probability ?? -1]),
  )
  const diagnoses = Object.entries(criteria).sort(
    ([a], [b]) => (confidence.get(b) ?? -1) - (confidence.get(a) ?? -1),
  )

  if (diagnoses.length === 0) {
    return (
      <p>
        <em>No diagnosis with a criteria table reached the threshold.</em>
      </p>
    )
  }

  return (
    <>
      {diagnoses.map(([diagnosis, diagnosisCriteria]) => {
        const diagnosisSynthesis = synthesis?.[diagnosis]
        return (
          <details key={diagnosis} className="card diagnosis" open>
            <summary className="card-header">
              <h3>{diagnosis}</h3>
              {diagnosisSynthesis && (
                <span className={`badge badge-${diagnosisSynthesis.assessment}`}>
                  {diagnosisSynthesis.assessment.replace(/_/g, ' ')}
                </span>
              )}
            </summary>
            <div className="card-body">
              {diagnosisSynthesis ? (
                <DiagnosticSynthesis data={diagnosisSynthesis} criteria={diagnosisCriteria} />
              ) : (
                <p>
                  <em>{inProgress ? 'Synthesizing…' : 'Synthesis not available'}</em>
                </p>
              )}
              <details className="disclosure">
                <summary>
                  <span>Criteria assessment</span>
                  <span className="count">{Object.keys(diagnosisCriteria.criteria).length} criteria</span>
                </summary>
                <div className="disclosure-body flush">
                  <CriteriaAssessment data={diagnosisCriteria} diagnosis={diagnosis} />
                </div>
              </details>
              {diagnosisSynthesis && (
                <Findings
                  diagnosis={diagnosis}
                  rules={diagnosisSynthesis.rule_results}
                  criteria={diagnosisCriteria.criteria}
                  temporal={diagnosisSynthesis.temporal_relationships}
                  criterion={diagnosisSynthesis.criterion_relationships}
                  qualifications={diagnosisSynthesis.qualification_assessments}
                />
              )}
            </div>
          </details>
        )
      })}
    </>
  )
}

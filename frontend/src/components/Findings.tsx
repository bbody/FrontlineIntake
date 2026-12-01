import type { CriterionResult, Finding, RuleResult } from '../api'
import EvidenceList from './EvidenceList'
import type { FollowUpSource } from './FollowUpContext'
import MissingInformation from './MissingInformation'

const label = (status: string) => status.replace(/_/g, ' ')

// "hypomanic_episode" -> "Hypomanic episode"
const humanize = (id: string) => {
  const text = id.replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

interface Lookups {
  rules: Record<string, RuleResult>
  criteria: Record<string, CriterionResult>
}

// One collapsible box per kind of finding, laid out like the criteria box.
function FindingsBox({
  title,
  findings,
  diagnosis,
  findingType,
  rules,
  criteria,
}: Lookups & {
  title: string
  findings: Finding[]
  diagnosis: string
  findingType: NonNullable<FollowUpSource['finding_type']>
}) {
  if (findings.length === 0) return null

  return (
    <details className="disclosure">
      <summary>
        <span>{title}</span>
        <span className="count">{findings.length}</span>
      </summary>
      <div className="disclosure-body flush">
        {findings.map((finding, i) => (
          <section key={i} className="crit">
            <header className="crit-head finding-head">
              <div className="finding-title">
                {(finding.qualification || finding.rule_id) && (
                  <h4>{finding.qualification ?? (finding.rule_id ? rules[finding.rule_id]?.name ?? humanize(finding.rule_id) : '')}</h4>
                )}
                {finding.criterion_ids && finding.criterion_ids.length > 0 && (
                  <div className="chips">
                    {finding.criterion_ids.map((id) => (
                      <span key={id} className="chip" title={criteria[id]?.criterion_name}>
                        {id}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              {finding.assessment && (
                <span className={`badge badge-${finding.assessment}`}>{label(finding.assessment)}</span>
              )}
            </header>
            <div className="crit-body">
              <p>{finding.clinical_assessment}</p>
              <EvidenceList quotes={finding.evidence} ranges={finding.evidence_index} />
              <MissingInformation
                items={finding.missing_information}
                source={{
                  stage: 'diagnostic_synthesis',
                  diagnosis,
                  finding_type: findingType,
                  criterion_ids: finding.criterion_ids,
                  rule_id: finding.rule_id,
                }}
              />
            </div>
          </section>
        ))}
      </div>
    </details>
  )
}

export default function Findings({
  temporal,
  criterion,
  qualifications,
  diagnosis,
  rules,
  criteria,
}: Lookups & {
  diagnosis: string
  temporal: Finding[]
  criterion: Finding[]
  qualifications: Finding[]
}) {
  return (
    <>
      <FindingsBox title="Temporal relationships" findings={temporal} rules={rules} criteria={criteria} diagnosis={diagnosis} findingType="temporal_relationships" />
      <FindingsBox title="Criterion relationships" findings={criterion} rules={rules} criteria={criteria} diagnosis={diagnosis} findingType="criterion_relationships" />
      <FindingsBox title="Qualifications" findings={qualifications} rules={rules} criteria={criteria} diagnosis={diagnosis} findingType="qualification_assessments" />
    </>
  )
}

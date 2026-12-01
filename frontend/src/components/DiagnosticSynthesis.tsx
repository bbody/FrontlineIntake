import { Fragment } from 'react'
import type { DiagnosisCriteria, DiagnosisSynthesis, RuleResult } from '../api'

const label = (status: string) => status.replace(/_/g, ' ')

type Logical = 'supported' | 'contradictory' | 'unresolved'

const SYMBOL: Record<Logical, string> = { supported: '✓', contradictory: '✗', unresolved: '?' }

// Same mapping the backend uses to evaluate rules: only "supported" counts as met,
// only "contradictory" counts against, everything else is unresolved.
const toLogical = (status: string): Logical =>
  status === 'supported' ? 'supported' : status === 'contradictory' ? 'contradictory' : 'unresolved'

interface RuleLine {
  requirement: string
  count: string
  criteria: string[]
}

// One line per check recorded for the rule, e.g. "At least 3 of 6 requirements supported" with 5/3.
function ruleLines(id: string, rule: RuleResult): RuleLine[] {
  const own = rule.checks.filter((check) => check.rule_id === id)
  const checks = own.length > 0 ? own : rule.checks.slice(-1)

  if (checks.length === 0) {
    return [{ requirement: 'Depends on its criteria', count: '–', criteria: [] }]
  }

  return checks.map((check) => ({
    requirement:
      check.operator === 'all_of'
        ? `All ${check.total} requirements supported`
        : check.operator === 'any_of'
          ? `At least 1 of ${check.total} requirements supported`
          : `At least ${check.required} of ${check.total} requirements supported`,
    count: `${check.supported}/${check.total}`,
    criteria: check.criterion_ids,
  }))
}

function RulesTable({ rules }: { rules: Record<string, RuleResult> }) {
  return (
    <div className="table-scroll">
      <table className="rules">
        <caption>Rules</caption>
        <thead>
          <tr>
            <th scope="col">Rule</th>
            <th scope="col">Requirement</th>
            <th scope="col" title="Requirements supported / total requirements">
              Supported
            </th>
            <th scope="col">Met</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(rules).map(([id, rule]) => {
            const lines = ruleLines(id, rule)
            const met = new Set(rule.satisfied_criteria)
            const extras = rule.unresolved_requirements.map((item) => item.description)
            const rowSpan = lines.length + (extras.length > 0 ? 1 : 0)
            return (
              <Fragment key={id}>
                {lines.map((line, index) => (
                  <tr key={index}>
                    {index === 0 && (
                      <th scope="row" rowSpan={rowSpan} className="left">
                        {rule.name}
                      </th>
                    )}
                    <td className="left">
                      {line.requirement}
                      {line.criteria.length > 0 && (
                        <div className="note">
                          {line.criteria.map((criterionId, i) => (
                            <Fragment key={criterionId}>
                              {i > 0 && ', '}
                              {met.has(criterionId) ? <strong>{criterionId}</strong> : criterionId}
                            </Fragment>
                          ))}
                        </div>
                      )}
                    </td>
                    <td>{line.count}</td>
                    {index === 0 && (
                      <td
                        rowSpan={rowSpan}
                        className={`result result-${rule.assessment}`}
                        title={label(rule.assessment)}
                      >
                        <span aria-label={label(rule.assessment)}>{SYMBOL[rule.assessment]}</span>
                      </td>
                    )}
                  </tr>
                ))}
                {extras.length > 0 && (
                  <tr>
                    <td className="left" colSpan={2}>
                      Also requires: {extras.join('; ')}
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function ResultTable({
  caption,
  columns,
}: {
  caption: string
  columns: { id: string; title: string; status: Logical }[]
}) {
  return (
    <div className="table-scroll">
      <table className="rules">
        <caption>{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.id} scope="col" title={column.title}>
                {column.id}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            {columns.map((column) => (
              <td
                key={column.id}
                className={`result result-${column.status}`}
                title={column.title}
              >
                <span aria-label={label(column.status)}>{SYMBOL[column.status]}</span>
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  )
}

export default function DiagnosticSynthesis({
  data,
  criteria,
}: {
  data: DiagnosisSynthesis
  criteria: DiagnosisCriteria
}) {
  return (
    <>
      <p>{data.clinical_summary}</p>
      <ResultTable
        caption="Criteria"
        columns={Object.entries(criteria.criteria).map(([id, criterion]) => ({
          id,
          title: `${criterion.criterion_name} (${label(criterion.assessment)})`,
          status: toLogical(criterion.assessment),
        }))}
      />
      <RulesTable rules={data.rule_results} />
    </>
  )
}

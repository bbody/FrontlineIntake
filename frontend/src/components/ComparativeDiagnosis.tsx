import type { ComparativeDiagnosis as Comparative } from '../api'

// How the diagnostic candidates compare, with the one that best explains the presentation first.
export default function ComparativeDiagnosis({ data }: { data: Comparative }) {
  return (
    <details className="card diagnosis" open>
      <summary className="card-header">
        <h3>{data.leading_candidate ?? 'No leading candidate'}</h3>
        <span className={`badge ${data.leading_candidate ? 'badge-supported' : 'badge-unresolved'}`}>
          {data.leading_candidate ? 'leading candidate' : 'none selected'}
        </span>
      </summary>
      <div className="card-body">
        <p>{data.comparative_assessment}</p>

        {data.alternative_candidates.length > 0 && (
          <div className="evidence">
            <h4>Alternative candidates</h4>
            <ul className="plain">
              {data.alternative_candidates.map((item) => (
                <li key={item.diagnosis}>
                  <strong>{item.diagnosis}</strong>: {item.comparative_assessment}
                </li>
              ))}
            </ul>
          </div>
        )}

        {data.potential_comorbidities.length > 0 && (
          <div className="evidence">
            <h4>Potential comorbidities</h4>
            <ul className="plain">
              {data.potential_comorbidities.map((item) => (
                <li key={item.diagnoses.join('|')}>
                  <strong>{item.diagnoses.join(' + ')}</strong>: {item.clinical_assessment}
                </li>
              ))}
            </ul>
          </div>
        )}

        {data.missing_information.length > 0 && (
          <div className="evidence">
            <h4>Missing information</h4>
            <ul className="plain">
              {data.missing_information.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </details>
  )
}

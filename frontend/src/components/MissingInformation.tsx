import { followUpKey, useFollowUps, type FollowUpSource } from './FollowUpContext'

// Same title and spacing as EvidenceList. Each item is a checkbox: ticking it adds the
// item, together with where it came from, to the follow-up questions for the patient.
export default function MissingInformation({
  items,
  source,
}: {
  items: string[]
  source: FollowUpSource
}) {
  const { selected, toggle } = useFollowUps()
  if (items.length === 0) return null

  const keys = new Set(selected.map(followUpKey))

  return (
    <div className="evidence">
      <h4>Missing information</h4>
      <ul className="plain checklist">
        {items.map((item) => {
          const followUp = { question: item, source }
          return (
            <li key={item}>
              <label>
                <input type="checkbox" checked={keys.has(followUpKey(followUp))} onChange={() => toggle(followUp)} />
                <span>{item}</span>
              </label>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { followUpKey, groupForAnswering, useFollowUps, type FollowUp } from './FollowUpContext'

// The ticked follow-up questions, each with a box for the doctor's answer.
export default function FollowUpModal({ items, onClose }: { items: FollowUp[]; onClose: () => void }) {
  const { canSubmit, submitAnswers } = useFollowUps()
  const [drafts, setDrafts] = useState<Record<string, string>>(() =>
    Object.fromEntries(items.map((item) => [followUpKey(item), item.answer ?? ''])),
  )
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && !saving && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose, saving])

  // Only answers that were typed or changed are submitted.
  const changed = items.filter((item) => {
    const text = (drafts[followUpKey(item)] ?? '').trim()
    return text !== '' && text !== (item.answer ?? '')
  })

  async function submit() {
    setSaving(true)
    setError(null)
    try {
      await submitAnswers(changed.map((item) => ({ item, text: drafts[followUpKey(item)] })))
      onClose()
    } catch (e) {
      setError((e as Error).message || 'Could not save the answers. Please try again.')
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={() => !saving && onClose()}>
      <div
        className="modal modal-narrow"
        role="dialog"
        aria-modal="true"
        aria-label="Follow-up questions"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <h3>Follow-up questions ({items.length})</h3>
          <button type="button" className="cart-close" onClick={onClose} disabled={saving} aria-label="Close">
            ✕
          </button>
        </div>
        <div className="modal-body">
          {[...groupForAnswering(items)].map(([heading, stages]) => (
            <section key={heading} className="answer-group">
              <h3 className="answer-heading">{heading}</h3>
              {[...stages].map(([stage, cards]) => (
                <div key={stage} className="answer-stage">
                  <h4 className="answer-stage-title">{stage}</h4>
                  {[...cards].map(([card, questions]) => (
                    <section key={card} className="answer-card">
                      <h5 className="answer-card-title">{card}</h5>
                      {questions.map((item) => {
                        const key = followUpKey(item)
                        return (
                          <label key={key} className="answer-question-block">
                            <span className="answer-question">{item.question}</span>
                            <textarea
                              rows={4}
                              value={drafts[key] ?? ''}
                              onChange={(event) =>
                                setDrafts((current) => ({ ...current, [key]: event.target.value }))
                              }
                              placeholder="Type the answer here…"
                              disabled={saving}
                            />
                          </label>
                        )
                      })}
                    </section>
                  ))}
                </div>
              ))}
            </section>
          ))}
          {!canSubmit && (
            <p className="answer-hint">Answers can be submitted once the patient has finished processing.</p>
          )}
          {error && <p className="error">{error}</p>}
        </div>
        <div className="modal-footer">
          <button type="button" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button type="button" className="primary" onClick={submit} disabled={saving || !canSubmit || changed.length === 0}>
            {saving ? 'Submitting…' : 'Submit'}
          </button>
        </div>
      </div>
    </div>
  )
}

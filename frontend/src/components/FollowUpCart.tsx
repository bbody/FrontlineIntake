import { useState } from 'react'
import FollowUpModal from './FollowUpModal'
import { followUpKey, groupFollowUps, sourceDetail, useFollowUps } from './FollowUpContext'

// Floating button (bottom right) that opens the list of collected follow-up questions.
export default function FollowUpCart() {
  const { selected, toggle, clear } = useFollowUps()
  const [open, setOpen] = useState(false)
  const [actionOpen, setActionOpen] = useState(false)


  return (
    <>
      {open && (
        <div className="cart-panel" role="dialog" aria-label="Follow-up questions">
          <div className="cart-header">
            <h3>Follow-up questions</h3>
            <button type="button" className="cart-close" onClick={() => setOpen(false)} aria-label="Close">
              ✕
            </button>
          </div>
          {selected.length === 0 ? (
            <p className="cart-empty">
              <em>Tick items under “Missing information” to collect questions to ask the patient.</em>
            </p>
          ) : (
            <>
              <div className="cart-list">
                {[...groupFollowUps(selected)].map(([group, subgroups]) => {
                  const entries = [...subgroups]
                  // A group with a single stage reads "Stage (Group)" instead of nesting one level.
                  const single = entries.length === 1
                  return (
                    <section key={group} className="cart-group">
                      <h4>{single ? `${entries[0][0]} (${group})` : group}</h4>
                      {entries.map(([subgroup, items]) => (
                        <div key={subgroup} className="cart-subgroup">
                          {!single && <h5>{subgroup}</h5>}
                          <ul className="checklist">
                            {items.map((item) => (
                              <li key={followUpKey(item)}>
                                <label>
                                  <input type="checkbox" checked onChange={() => toggle(item)} />
                                  <span>
                                    {item.question}
                                    {sourceDetail(item.source) && (
                                      <span className="source">{sourceDetail(item.source)}</span>
                                    )}
                                  </span>
                                </label>
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </section>
                  )
                })}
              </div>
              <div className="cart-footer">
                <button type="button" onClick={clear}>
                  Clear all
                </button>
                <button type="button" onClick={() => setActionOpen(true)}>
                  Action
                </button>
              </div>
            </>
          )}
        </div>
      )}
      {actionOpen && <FollowUpModal items={selected} onClose={() => setActionOpen(false)} />}
      <button
        type="button"
        className="cart-fab"
        onClick={() => setOpen((value) => !value)}
        aria-label={`Follow-up questions (${selected.length})`}
        aria-expanded={open}
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="5" y="4" width="14" height="17" rx="2" />
          <path d="M9 4V3h6v1" />
          <path d="m9 12 2 2 4-4" />
          <path d="M9 17h6" />
        </svg>
        {selected.length > 0 && <span className="cart-count">{selected.length}</span>}
      </button>
    </>
  )
}

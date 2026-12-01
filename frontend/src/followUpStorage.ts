import type { FollowUp } from './api'

// The questions the doctor has ticked are kept in this browser, per patient. Only the answers are
// stored on the server. Storage can be unavailable (private windows, blocked site data), so every
// access is guarded and the page works without it.
const key = (patientId: number) => `followups:${patientId}`

export function loadFollowUps(patientId: number): FollowUp[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(key(patientId)) ?? '[]')
    if (!Array.isArray(parsed)) return []
    return parsed
      .filter(
        (item): item is FollowUp =>
          typeof item?.question === 'string' && typeof item?.source === 'object' && item.source !== null,
      )
      .map(({ question, source }) => ({ question, source }))
  } catch {
    return []
  }
}

export function storeFollowUps(patientId: number, items: FollowUp[]): void {
  try {
    // Answers are not kept here; they come from the server.
    const plain = items.map(({ question, source }) => ({ question, source }))
    localStorage.setItem(key(patientId), JSON.stringify(plain))
  } catch {
    // Nothing to do: the list just won't survive a reload.
  }
}

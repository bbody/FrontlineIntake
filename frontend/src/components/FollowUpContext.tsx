import { createContext, useContext } from 'react'
import type { FollowUp, FollowUpSource } from '../api'

export type { FollowUp, FollowUpSource } from '../api'

// The same question can come from several places, so identity includes the source. Keys are
// sorted and empty values dropped, so a source built here matches the same one loaded from the server.
const canonical = (value: unknown): unknown =>
  Array.isArray(value)
    ? value.map(canonical)
    : value && typeof value === 'object'
      ? Object.fromEntries(
          Object.entries(value)
            .filter(([, v]) => v !== null && v !== undefined)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([k, v]) => [k, canonical(v)]),
        )
      : value

export const followUpKey = (item: FollowUp) => JSON.stringify(canonical([item.question, item.source]))

const STAGE_LABEL: Record<FollowUpSource['stage'], string> = {
  symptom_details: 'Symptom analysis',
  criteria_assessment: 'Criteria assessment',
  diagnostic_synthesis: 'Diagnosis synthesis',
}

const FINDING_LABEL: Record<NonNullable<FollowUpSource['finding_type']>, string> = {
  temporal_relationships: 'Temporal relationships',
  criterion_relationships: 'Criterion relationships',
  qualification_assessments: 'Qualifications',
}

/** Top-level group in the cart: the diagnosis, or "Symptoms" for the symptom analysis. */
export const groupTitle = (source: FollowUpSource) => source.diagnosis ?? 'Symptoms'

/** Second level: the stage (and kind of finding) within the group. */
export function subgroupTitle(source: FollowUpSource): string {
  if (source.stage === 'symptom_details') return source.symptom ?? STAGE_LABEL.symptom_details
  if (source.stage === 'diagnostic_synthesis' && source.finding_type) {
    return `${STAGE_LABEL.diagnostic_synthesis} › ${FINDING_LABEL[source.finding_type]}`
  }
  return STAGE_LABEL[source.stage]
}

/** The specific criteria / rule a question relates to. */
export function sourceDetail(source: FollowUpSource): string {
  const parts: string[] = []
  if (source.criterion_id) parts.push(source.criterion_id)
  if (source.criterion_ids && source.criterion_ids.length > 0) parts.push(source.criterion_ids.join(', '))
  if (source.rule_id) parts.push(`Rule ${source.rule_id}`)
  return parts.join(' · ')
}

/** Group items as diagnosis → stage, keeping the order they were first added. */
export function groupFollowUps(items: FollowUp[]) {
  const groups = new Map<string, Map<string, FollowUp[]>>()
  for (const item of items) {
    const group = groups.get(groupTitle(item.source)) ?? new Map<string, FollowUp[]>()
    const subgroup = subgroupTitle(item.source)
    group.set(subgroup, [...(group.get(subgroup) ?? []), item])
    groups.set(groupTitle(item.source), group)
  }
  return groups
}

/** Stage label for the answer dialog, e.g. "Criteria assessment". */
export function stageTitle(source: FollowUpSource): string {
  if (source.stage === 'diagnostic_synthesis' && source.finding_type) {
    return `${STAGE_LABEL.diagnostic_synthesis} › ${FINDING_LABEL[source.finding_type]}`
  }
  return STAGE_LABEL[source.stage]
}

/** What a question is about, used as the title of its card: the symptom, criterion or rule. */
export function cardTitle(source: FollowUpSource): string {
  if (source.stage === 'symptom_details') return source.symptom ?? 'Symptom'
  return sourceDetail(source) || 'General'
}

/** Group items as heading → stage → card, keeping the order they were first added. */
export function groupForAnswering(items: FollowUp[]) {
  const headings = new Map<string, Map<string, Map<string, FollowUp[]>>>()
  for (const item of items) {
    const stages = headings.get(groupTitle(item.source)) ?? new Map<string, Map<string, FollowUp[]>>()
    const cards = stages.get(stageTitle(item.source)) ?? new Map<string, FollowUp[]>()
    const card = cardTitle(item.source)
    cards.set(card, [...(cards.get(card) ?? []), item])
    stages.set(stageTitle(item.source), cards)
    headings.set(groupTitle(item.source), stages)
  }
  return headings
}

interface FollowUpContextValue {
  /** The questions that are ticked, in the order they were added. */
  selected: FollowUp[]
  toggle: (item: FollowUp) => void
  /** Answers can only be submitted once the patient has been processed. */
  canSubmit: boolean
  /** Save answers typed in by the doctor. Rejects if saving fails. */
  submitAnswers: (entries: { item: FollowUp; text: string }[]) => Promise<void>
  clear: () => void
}

// A "shopping cart" of follow-up questions, shared by every missing-information list.
export const FollowUpContext = createContext<FollowUpContextValue>({
  selected: [],
  toggle: () => {},
  canSubmit: false,
  submitAnswers: async () => {},
  clear: () => {},
})

export const useFollowUps = () => useContext(FollowUpContext)

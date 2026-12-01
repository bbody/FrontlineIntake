export interface SymptomDetails {
  symptom: string
  assessment: 'supported' | 'ambiguous' | 'unsupported' | 'contradictory' | 'missing'
  description: string
  temporal_characteristics: string | null
  severity: string | null
  context: string | null
  functional_impairment: string | null
  evidence: string[]
  missing_information: string[]
  evidence_index: { start: number; end: number }[]
}

export interface DiagnosisProbability {
  diagnosis: string
  probability: number | null
  status: string
}

export interface PreliminaryDiagnosis {
  preliminary_diagnosis: string | null
  preliminary_diagnosis_probability: number | null
  diagnosis_probabilities: DiagnosisProbability[]
}

export interface CriterionResult {
  criterion_name: string
  clinical_assessment: string
  temporal_assessment: string | null
  evidence: string[]
  missing_information: string[]
  assessment:
    | 'supported'
    | 'temporally_unconfirmed'
    | 'partially_supported'
    | 'unsupported'
    | 'contradictory'
    | 'missing'
  evidence_index: { start: number; end: number }[]
}

export interface DiagnosisCriteria {
  criteria: Record<string, CriterionResult>
}

export interface Finding {
  clinical_assessment: string
  evidence: string[]
  missing_information: string[]
  evidence_index: { start: number; end: number }[]
  criterion_ids?: string[]
  rule_id?: string
  qualification?: string
  assessment?: 'supported' | 'contradictory' | 'unresolved'
}

export interface RuleCheck {
  rule_id: string
  operator: 'all_of' | 'any_of' | 'at_least'
  required: number
  total: number
  supported: number
  unresolved: number
  contradictory: number
  assessment: 'supported' | 'contradictory' | 'unresolved'
  criterion_ids: string[]
}

export interface UnresolvedRequirement {
  type: 'temporal' | 'qualification'
  description: string
}

export interface RuleResult {
  name: string
  assessment: 'supported' | 'contradictory' | 'unresolved'
  satisfied_criteria: string[]
  unresolved_criteria: string[]
  contradictory_criteria: string[]
  checks: RuleCheck[]
  unresolved_requirements: UnresolvedRequirement[]
}

export interface DiagnosisSynthesis {
  rule_results: Record<string, RuleResult>
  temporal_relationships: Finding[]
  criterion_relationships: Finding[]
  qualification_assessments: Finding[]
  clinical_summary: string
  assessment: string
}

/** Where a follow-up question came from, so it can be traced back to its stage and diagnosis. */
export interface FollowUpSource {
  stage: 'symptom_details' | 'criteria_assessment' | 'diagnostic_synthesis'
  diagnosis?: string
  symptom?: string
  criterion_id?: string
  finding_type?: 'temporal_relationships' | 'criterion_relationships' | 'qualification_assessments'
  criterion_ids?: string[]
  rule_id?: string
}

export interface FollowUp {
  question: string
  source: FollowUpSource
  /** The doctor's latest answer, once one has been submitted. */
  answer?: string
}

export interface ComparativeDiagnosis {
  comparative_assessment: string
  alternative_candidates: { diagnosis: string; comparative_assessment: string }[]
  potential_comorbidities: { diagnoses: string[]; clinical_assessment: string }[]
  missing_information: string[]
  leading_candidate: string | null
}

export interface Patient {
  id: number
  presenting_notes: string
  status: string
  symptoms: string[] | null
  symptom_details: SymptomDetails[] | null
  preliminary_diagnosis: PreliminaryDiagnosis | null
  criterion_assessments: Record<string, DiagnosisCriteria> | null
  diagnostic_synthesis: Record<string, DiagnosisSynthesis> | null
  comparative_diagnosis: ComparativeDiagnosis | null
  /** The questions that have been answered, with their latest answer. */
  followup_questions: FollowUp[]
  created_at: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    // Use the server's explanation when it gives one (for example why a request was refused).
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
    const detail = typeof body?.detail === 'string' ? body.detail : null
    throw new Error(
      response.status === 404 ? 'Patient not found' : (detail ?? `Request failed (${response.status})`),
    )
  }
  return response.json() as Promise<T>
}

export const createPatient = (presenting_notes: string) =>
  request<{ id: number }>('/patients', {
    method: 'POST',
    body: JSON.stringify({ presenting_notes }),
  })

export const retryPatient = (id: number) =>
  request<Patient>(`/patients/${id}/retry`, { method: 'POST' })

export const getPatient = (id: number) => request<Patient>(`/patients/${id}`)

/** Save the doctor's answers. Returns the patient's follow-up questions with their answers. */
export const submitFollowUpAnswers = (
  id: number,
  answers: { question: string; source: FollowUpSource; text: string }[],
) =>
  request<FollowUp[]>(`/patients/${id}/followup-answers`, {
    method: 'POST',
    body: JSON.stringify(answers),
  })

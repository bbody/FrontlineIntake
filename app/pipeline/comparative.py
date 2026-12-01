"""Comparative diagnosis: compare the diagnostic candidates and pick the leading one."""

import json

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client


class AlternativeCandidate(BaseModel):
    diagnosis: str
    comparative_assessment: str


class PotentialComorbidity(BaseModel):
    diagnoses: list[str]
    clinical_assessment: str


class ComparativeDiagnosis(BaseModel):
    comparative_assessment: str
    alternative_candidates: list[AlternativeCandidate]
    potential_comorbidities: list[PotentialComorbidity]
    missing_information: list[str]
    leading_candidate: str | None


comparative_diagnosis_instructions = """
You are assisting a clinician in reviewing a patient's
self-reported psychiatric intake narrative.

You are provided with:
- The original patient narrative.
- A collection of evaluated diagnostic candidates.
- An overall assessment and clinical synthesis for
  each diagnostic candidate.

Your task is to comparatively evaluate the diagnostic
candidates and identify which best accounts for the
patient's clinical presentation.

Comparative assessment:
- Compare the clinical findings supporting each
  diagnostic candidate.
- Identify clinical features that distinguish between
  the candidates.
- Identify symptoms that are shared across candidates
  and therefore provide limited discriminatory value.
- Consider differences in symptom characteristics,
  temporal relationships, functional impairment and
  diagnostic exclusions.
- Consider the strength, specificity and completeness
  of the available evidence.
- Explain why certain candidates are better supported
  than others.
- Do not rank candidates solely according to their
  overall assessment category or the number of
  supported diagnostic criteria.

Leading candidate:
- Assess whether each diagnostic candidate has sufficient
  clinical support to warrant further investigation before
  considering its relative standing against other candidates.
- Identify the candidate that provides the most coherent
  explanation of the available clinical evidence.
- A candidate may be selected even when its complete
  diagnostic requirements have not been established.
- Do not select a candidate merely because it is the only
  candidate supplied.
- Do not select a candidate merely because it is better
  supported than other weakly supported candidates.
- An assessment of "partially_supported" does not
  automatically justify selection as the leading candidate.
- Apply the same standard of clinical support regardless
  of how many candidates have been evaluated.
- Return null if none of the supplied candidates has
  sufficient clinical support to warrant selection.
- If no leading candidate is selected, explain why.
- Do not imply that unevaluated diagnoses have been excluded.
- Select only from the supplied diagnostic candidates.

Alternative candidates:
- Explain why alternative diagnostic candidates are
  less supported or remain plausible.
- Identify evidence that supports or challenges each
  alternative.
- Do not rule out a candidate solely because another
  candidate is better supported.
- Distinguish contradictory evidence from missing
  or insufficient information.

Comorbidity:
- Consider whether multiple diagnostic candidates
  could coexist rather than represent competing
  explanations.
- Do not assume that diagnostic candidates are
  mutually exclusive.
- Identify potential comorbidities only where supported
  by the available clinical evidence.

Diagnostic uncertainty:
- Identify unresolved clinical information that would
  help distinguish between the diagnostic candidates.
- Prioritize information with meaningful discriminatory
  value.
- Avoid repeating every individual criterion-level
  information gap.

General rules:
- Ground the comparative assessment in the original
  narrative and supplied diagnostic syntheses.
- Do not reassess individual diagnostic criteria.
- Do not override the supplied diagnostic assessments.
- Do not invent clinical information.
- Do not assign diagnostic probabilities.
- Always present disorders as diagnostic candidates,
  not confirmed clinical diagnoses.
- Be concise, clinically precise and evidence-grounded.
"""


def synthesize_comparative_diagnosis(narrative: str, diagnostic_synthesis: dict) -> dict:
    """Compare the diagnoses. `diagnostic_synthesis` maps each diagnosis to its synthesis."""
    payload = {
        "patient_narrative": narrative,
        "diagnostic_candidates": {
            diagnosis: {
                "assessment": synthesis["assessment"],
                "clinical_summary": synthesis["clinical_summary"],
            }
            for diagnosis, synthesis in diagnostic_synthesis.items()
        },
    }

    request = {
        "model": settings.openai_model,
        "instructions": comparative_diagnosis_instructions,
        "input": json.dumps(payload, ensure_ascii=False),
        "text_format": ComparativeDiagnosis,
    }
    with artifacts.record_call(["06_comparative_diagnosis"], request) as call:
        response = call.response = get_client().responses.parse(**request)

    assessment = response.output_parsed
    if assessment is None:
        raise ValueError("No comparative diagnostic assessment returned")

    # The leading candidate must be one of the diagnoses that were evaluated.
    if assessment.leading_candidate is not None and assessment.leading_candidate not in diagnostic_synthesis:
        raise ValueError(f"Unknown leading candidate: {assessment.leading_candidate}")

    return assessment.model_dump()

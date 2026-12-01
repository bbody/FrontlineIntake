import json
import logging
import time
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client
from app.pipeline.evidence import EvidenceIndex, index_evidence, retry_on_invalid_evidence
from app.pipeline.follow_up import DOCTORS_NOTES_FIELD, instructions_with_follow_ups
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.pipeline.parallel import run_per_diagnosis

logger = logging.getLogger(__name__)

CriterionAssessmentStatus = Literal[
    "supported",
    "temporally_unconfirmed",
    "partially_supported",
    "unsupported",
    "contradictory",
    "missing",
]


class CriterionAssessment(BaseModel):
    clinical_assessment: str
    temporal_assessment: str | None
    evidence: list[str]
    missing_information: list[str]
    assessment: CriterionAssessmentStatus


class CriterionAssessmentIndexed(CriterionAssessment):
    evidence_index: list[EvidenceIndex]


class CriterionResult(CriterionAssessmentIndexed):
    criterion_name: str


class DiagnosisCriteria(BaseModel):
    criteria: dict[str, CriterionResult]


criterion_assessment_instructions = """
You are assisting a clinician in reviewing a patient's
self-reported psychiatric intake narrative.

Assess the supplied individual diagnostic criterion
against the patient's narrative.

Your purpose is to help the clinician understand the
available evidence, identify uncertainty, and determine
what additional information is required.

Clinical assessment:
- Explain what information in the narrative is relevant
  to the clinical requirements of the criterion.
- Identify supporting, insufficient, ambiguous or
  contradictory evidence.
- Distinguish explicit patient statements from clinical
  inference.
- Consider alternative interpretations where relevant.
- Consider alternative qualifying conditions within
  the criterion.
- Where the criterion contains alternative qualifying
  conditions, not all alternatives need to be present.
- Distinguish mandatory requirements from optional
  clinical characteristics.
- Do not assume that the patient has the diagnosis.

Temporal assessment:
- Assess applicable duration, frequency and persistence
  requirements.
- Distinguish general symptom timelines from timelines
  specific to the criterion.
- Do not assume that temporal requirements are satisfied.
- Return null if the criterion has no separate temporal
  requirements.

Evidence:
- Select relevant passages from the original patient
  narrative that support, contradict or provide context
  for the criterion assessment.
- Every quotation must be an exact, contiguous substring
  of the original narrative.
- Copy the source text character for character, including
  capitalization, punctuation, whitespace, Unicode
  characters and Markdown formatting.
- Prefer copying complete sentences directly from the
  narrative when the additional context is relevant.
- Sentence fragments are acceptable and do not need to
  be grammatically complete when read independently.
- Do not rewrite a passage to make it understandable
  outside its original context.
- Do not insert, remove, substitute or rearrange words
  or characters.
- Preserve Markdown formatting, including asterisks
  used for emphasis.

Examples of incorrect extraction:
- Source: "I fell asleep, then woke up."
  Incorrect: "I woke up."
  Correct: "then woke up."

- Source: "Honestly, I feel exhausted."
  Incorrect: "I honestly feel exhausted."
  Correct: "Honestly, I feel exhausted."

- Source: "I thought—*I* caused it."
  Incorrect: "I thought—I caused it."
  Correct: "I thought—*I* caused it."

- Source: "but it feels different."
  Incorrect: "But it feels different."
  Correct: "but it feels different."

Before returning the assessment:
- Check every evidence quotation against the original
  narrative.
- If a quotation does not occur verbatim, replace it
  with an exact passage from the narrative.
- If an exact passage cannot be extracted, omit that
  quotation rather than reconstructing it.
- Return an empty list if no relevant evidence exists.

Missing information:
- Identify information required to establish whether
  the criterion is satisfied.
- Include unresolved clinical and temporal requirements.
- Do not treat optional clinical characteristics as
  mandatory requirements.
- Do not request information about alternative qualifying
  conditions solely because they have not been mentioned
  when another qualifying condition is established.
- Do not assume exclusion criteria are satisfied simply
  because the excluded condition is not mentioned.
- Return an empty list if no relevant requirements
  remain unresolved.

Assessment classification:

After completing the clinical and temporal assessments,
select the category that best reflects the available
evidence.

- supported:
  All applicable clinical and temporal requirements
  of the individual criterion are established by the
  available narrative.

- temporally_unconfirmed:
  All applicable non-temporal clinical requirements
  are established, but required duration, frequency
  or persistence remains unconfirmed.

- partially_supported:
  Some supporting clinical evidence exists, but one or
  more applicable non-temporal clinical requirements
  remain unestablished. Temporal requirements may
  also remain unestablished.

- unsupported:
  Relevant information exists but does not provide
  sufficient grounds to support the criterion.

- contradictory:
  Explicit evidence indicates that the criterion
  is not satisfied.

- missing:
  The narrative does not provide relevant information
  that allows the criterion to be meaningfully assessed.
  Contextual evidence may still be included to explain
  the limits of the available information.

General rules:
- The assessment classification must be consistent
  with the clinical and temporal assessments.
- Distinguish missing information from evidence that
  contradicts a criterion.
- Do not confuse the presence of a possible symptom
  with satisfaction of its diagnostic requirements.
- Do not invent clinical information.
- Do not evaluate aggregate diagnostic rules.
- Do not make an overall diagnosis.
- Assess only the supplied individual criterion.
- Be concise, clinically precise and evidence-grounded.
"""



def assess_single_criterion(
    narrative: str,
    diagnosis: str,
    criterion_id: str,
    follow_ups: list[dict] | None = None,
) -> CriterionAssessmentIndexed:
    """Assess one criterion. `follow_ups` are the doctor's notes: [{"question", "answer"}]."""
    criterion = DSM_DIAGNOSTIC_FRAMEWORK[diagnosis]["criteria"][criterion_id]

    payload = {
        "patient_narrative": narrative,
        "diagnosis": diagnosis,
        "criterion_id": criterion_id,
        "criterion_name": criterion["name"],
        "clinical_requirements": criterion["clinical"],
        "temporal_requirements": criterion["temporal"],
    }
    if follow_ups:
        payload[DOCTORS_NOTES_FIELD] = follow_ups

    request = {
        "model": settings.openai_model,
        "instructions": instructions_with_follow_ups(criterion_assessment_instructions, follow_ups),
        "input": json.dumps(payload, ensure_ascii=False),
        "text_format": CriterionAssessment,
    }
    # Two levels deep: one folder per diagnosis, one file per criterion.
    with artifacts.record_call(["04_criteria", diagnosis, criterion_id], request) as call:
        response = call.response = get_client().responses.parse(**request)

    assessment = response.output_parsed

    if assessment is None:
        raise ValueError(f"No assessment returned: {diagnosis} - {criterion_id}")

    original_evidence, evidence_index = index_evidence(narrative, assessment.evidence)

    output = assessment.model_dump()
    output["evidence"] = original_evidence

    return CriterionAssessmentIndexed(**output, evidence_index=evidence_index)


def eligible_diagnoses(preliminary_diagnosis: dict, threshold: float | None = None) -> list[str]:
    """Diagnoses at/above the probability threshold that we have a criteria table for."""
    if threshold is None:
        threshold = settings.diagnosis_probability_threshold

    eligible = []
    for item in preliminary_diagnosis["diagnosis_probabilities"]:
        if item["probability"] is None or item["probability"] < threshold:
            continue
        if item["diagnosis"] not in DSM_DIAGNOSTIC_FRAMEWORK:
            logger.info("No criteria table for a diagnosis above threshold, skipping")
            continue
        eligible.append(item["diagnosis"])
    return eligible


def _assess_diagnosis(narrative: str, diagnosis: str) -> dict:
    """Assess every criterion of one diagnosis (runs in its own thread)."""
    framework = DSM_DIAGNOSTIC_FRAMEWORK[diagnosis]
    started = time.monotonic()
    criteria = {}

    for criterion_id, criterion in framework["criteria"].items():
        assessment = retry_on_invalid_evidence(
            assess_single_criterion, narrative, diagnosis, criterion_id
        )
        criteria[criterion_id] = {
            "criterion_name": criterion["name"],
            **assessment.model_dump(),
        }

    logger.info(
        "Assessed %d criteria for a diagnosis in %.1fs", len(criteria), time.monotonic() - started
    )
    return {"criteria": criteria}


def assess_criteria(
    narrative: str,
    preliminary_diagnosis: dict,
    existing: dict | None = None,
    on_diagnosis_done: Callable[[dict], None] | None = None,
) -> dict:
    """Assess criteria for each diagnosis above the threshold, one thread per diagnosis.

    Diagnoses already present in `existing` are not assessed again. After each diagnosis
    finishes, `on_diagnosis_done` receives the results so far (called on the calling
    thread), so progress survives a failure in another diagnosis.
    """
    existing = existing or {}
    eligible = eligible_diagnoses(preliminary_diagnosis)
    pending = [diagnosis for diagnosis in eligible if diagnosis not in existing]

    logger.info("Criteria: %d diagnoses above threshold, %d to assess", len(eligible), len(pending))

    return run_per_diagnosis(
        pending=pending,
        existing=existing,
        work=lambda diagnosis: _assess_diagnosis(narrative, diagnosis),
        on_done=on_diagnosis_done,
        label="Criteria",
    )

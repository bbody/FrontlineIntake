import json
import logging
import time
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client
from app.pipeline.criteria import CriterionAssessmentStatus
from app.pipeline.evidence import EvidenceIndex, index_evidence, retry_on_invalid_evidence
from app.pipeline.follow_up import DOCTORS_NOTES_FIELD, instructions_with_follow_ups
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.pipeline.parallel import run_per_diagnosis
from app.pipeline.rules import CRITERION_LOGICAL_STATES, evaluate_rules_detailed

logger = logging.getLogger(__name__)


SynthesisAssessmentStatus = Literal[
    "supported",
    "contradictory",
    "unresolved",
]


class SynthesisFinding(BaseModel):
    clinical_assessment: str
    evidence: list[str]
    missing_information: list[str]


class TemporalRelationship(SynthesisFinding):
    rule_id: str
    criterion_ids: list[str]
    assessment: SynthesisAssessmentStatus


class CriterionRelationship(SynthesisFinding):
    criterion_ids: list[str]


class QualificationAssessment(SynthesisFinding):
    rule_id: str
    qualification: str
    criterion_ids: list[str]
    assessment: SynthesisAssessmentStatus


class DiagnosticSynthesis(BaseModel):  # LLM output
    temporal_relationships: list[TemporalRelationship]
    criterion_relationships: list[CriterionRelationship]
    qualification_assessments: list[QualificationAssessment]
    clinical_summary: str
    assessment: CriterionAssessmentStatus


class FindingIndexed(BaseModel):
    """Evidence positions attached to each structured finding."""

    evidence_index: list[EvidenceIndex]


class TemporalRelationshipIndexed(TemporalRelationship, FindingIndexed):
    pass


class CriterionRelationshipIndexed(CriterionRelationship, FindingIndexed):
    pass


class QualificationAssessmentIndexed(QualificationAssessment, FindingIndexed):
    pass


class DiagnosisSynthesis(BaseModel):
    rule_results: dict[str, Any]
    temporal_relationships: list[TemporalRelationshipIndexed]
    criterion_relationships: list[CriterionRelationshipIndexed]
    qualification_assessments: list[QualificationAssessmentIndexed]
    clinical_summary: str
    assessment: CriterionAssessmentStatus


diagnostic_synthesis_instructions = """
You are assisting a clinician in reviewing a patient's
self-reported psychiatric intake narrative.

You are provided with:
- The original patient narrative.
- The diagnostic criteria and their individual assessments.
- A deterministic evaluation of the diagnostic rules.

Your task is to investigate unresolved clinical relationships
and additional diagnostic requirements identified by the
rule evaluation, synthesise the available findings, and
assess the overall support for the diagnostic candidate.

Rule evaluation:
- Treat the supplied rule evaluation as the current
  computational assessment of the diagnostic requirements.
- Do not repeat the logical evaluation of diagnostic rules.
- Do not reinterpret counts, thresholds or logical operators.
- Do not override the individual criterion assessments
  or evaluated rule outcomes.
- Unresolved requirements indicate insufficient information,
  not evidence that a diagnosis is absent.

Temporal relationships:
- Assess the unresolved shared temporal requirements
  identified in the rule evaluation.
- Determine whether sufficient qualifying symptoms occurred
  within the required common time period.
- Do not require every candidate symptom to occur together
  when the evaluated rule requires only a subset.
- Distinguish individual symptom duration from temporal
  co-occurrence.
- Do not assume that symptoms occurred simultaneously
  simply because they appear in the same narrative.
- Do not assume that a general symptom onset applies
  equally to every individual symptom.

Relationships between criteria:
- Identify where multiple criteria rely on the same
  ambiguous clinical evidence.
- Assess whether the evidence describes distinct clinical
  phenomena or alternative interpretations of one experience.
- Shared evidence does not automatically invalidate
  individual criterion assessments.
- Report only clinically meaningful relationships.

Additional qualifications:
- Assess each unresolved clinical qualification identified
  in the rule evaluation.
- Do not introduce additional diagnostic requirements.
- Assess each distinct requirement once, even if inherited
  by multiple evaluated rules.
- Associate the assessment with its originating rule ID.

Relationship and qualification assessment categories:
- supported:
  The available evidence establishes the relationship
  or qualification.
- contradictory:
  Explicit evidence indicates that the relationship
  or qualification is not satisfied.
- unresolved:
  Insufficient information is available to establish
  whether the relationship or qualification is satisfied.

Evidence:
- Ground all findings in the original patient narrative.
- Reference the relevant criterion and rule identifiers.
- Extract evidence directly from the narrative.
- Copy quotations exactly as they appear in the narrative,
  preserving word use, punctuation, whitespace and Markdown.
- Do not paraphrase or reconstruct quotations.
- Do not substitute, add or remove words from quotations.
- Return an empty evidence list if no relevant evidence
  is available.

Missing information:
- Identify information required to resolve the identified
  relationships and qualifications.
- Avoid repeating information already requested during
  individual criterion assessment.
- Distinguish mandatory diagnostic requirements from
  supplementary clinical information.

Clinical summary:
- Synthesise the individual criterion assessments, evaluated
  diagnostic rules, temporal relationships, relationships
  between criteria and additional qualification assessments
  into a concise clinical summary.
- Explain what supports the diagnostic candidate, what
  challenges it, and what remains unresolved.
- Distinguish established findings from uncertain
  interpretations.
- Explain how the unresolved requirements affect the
  overall support for the diagnostic candidate.
- Distinguish contradictory evidence from insufficient
  or missing information.
- Do not assign a diagnostic probability.

Overall assessment:

After completing the synthesis and clinical summary,
select the assessment category that best represents
the overall support for the diagnostic candidate.

- supported:
  All required diagnostic criteria, relationships and
  qualifications are supported by the available evidence.

- temporally_unconfirmed:
  All applicable non-temporal diagnostic requirements
  are supported, but required duration, frequency,
  persistence or temporal relationships remain unconfirmed.

- partially_supported:
  Meaningful clinical evidence supports the diagnostic
  candidate, but one or more required non-temporal
  diagnostic criteria or qualifications remain unresolved.
  Temporal requirements may also remain unresolved.

- unsupported:
  Relevant clinical information exists but does not
  provide sufficient grounds for supporting the
  diagnostic candidate.

- contradictory:
  Explicit clinical evidence indicates that a mandatory
  diagnostic requirement cannot be satisfied, taking
  into account any alternative qualifying conditions
  permitted by the diagnostic framework.

- missing:
  Insufficient relevant clinical information is available
  to meaningfully assess the diagnostic candidate.

Overall assessment rules:
- The overall assessment must be consistent with the
  clinical summary, individual criterion assessments,
  evaluated diagnostic rules and synthesis findings.
- Consider the diagnostic requirements collectively
  rather than simply counting supported criteria.
- Do not classify a diagnostic candidate as supported
  when mandatory diagnostic requirements remain unresolved.
- Do not classify a diagnostic candidate as contradictory
  solely because required information is missing.
- Do not assume that diagnostic exclusions are satisfied
  simply because the excluded conditions are not mentioned.
- Do not confuse partial support for a diagnostic candidate
  with satisfaction of its complete diagnostic requirements.
- Always present the disorder as a diagnostic candidate,
  regardless of its assessment classification.

General rules:
- Do not reassess individual diagnostic criteria.
- Do not repeat deterministic rule evaluation.
- Do not override existing assessment results.
- Do not invent clinical information.
- Do not compare the candidate against other diagnoses.
- Do not present any diagnostic candidate as a confirmed
  clinical diagnosis.
- Be concise, clinically precise and evidence-grounded.
"""



def synthesize_single_diagnosis(
    narrative: str,
    diagnosis: str,
    criterion_assessments: dict,
    follow_ups: list[dict] | None = None,
) -> dict:
    """Synthesize one diagnosis. `follow_ups` are the doctor's notes: [{"question", "answer"}]."""
    framework = DSM_DIAGNOSTIC_FRAMEWORK[diagnosis]

    # Translate clinical assessments into logical states
    criterion_results = {
        criterion_id: CRITERION_LOGICAL_STATES[assessment["assessment"]]
        for criterion_id, assessment in criterion_assessments.items()
    }

    # Deterministically evaluate diagnostic rules
    rule_results = evaluate_rules_detailed(
        rules=framework["rules"],
        criterion_results=criterion_results,
    )

    # Combine criterion definitions and assessments
    criteria = {
        criterion_id: {
            "name": criterion["name"],
            "clinical_requirements": criterion["clinical"],
            "temporal_requirements": criterion["temporal"],
            "assessment": {
                key: value
                for key, value in criterion_assessments[criterion_id].items()
                if key not in {"criterion_name", "evidence_index"}
            },
        }
        for criterion_id, criterion in framework["criteria"].items()
    }

    payload = {
        "patient_narrative": narrative,
        "diagnosis": diagnosis,
        "framework": framework["framework"],
        "criteria": criteria,
        "rule_results": rule_results,
    }
    if follow_ups:
        payload[DOCTORS_NOTES_FIELD] = follow_ups

    request = {
        "model": settings.openai_model,
        "instructions": instructions_with_follow_ups(diagnostic_synthesis_instructions, follow_ups),
        "input": json.dumps(payload, ensure_ascii=False),
        "text_format": DiagnosticSynthesis,
    }
    with artifacts.record_call(["05_synthesis", diagnosis], request) as call:
        response = call.response = get_client().responses.parse(**request)

    synthesis = response.output_parsed

    if synthesis is None:
        raise ValueError(f"No diagnostic synthesis returned: {diagnosis}")

    output = synthesis.model_dump()

    # Validate and index evidence in structured findings
    for field in (
        "temporal_relationships",
        "criterion_relationships",
        "qualification_assessments",
    ):
        for finding in output[field]:
            original_evidence, evidence_index = index_evidence(narrative, finding["evidence"])
            finding["evidence"] = original_evidence
            finding["evidence_index"] = [index.model_dump() for index in evidence_index]

    return {"rule_results": rule_results, **output}


def _synthesize_diagnosis(narrative: str, diagnosis: str, criteria: dict) -> dict:
    started = time.monotonic()
    result = retry_on_invalid_evidence(synthesize_single_diagnosis, narrative, diagnosis, criteria)
    logger.info("Synthesized a diagnosis in %.1fs", time.monotonic() - started)
    return result


def synthesize_diagnoses(
    narrative: str,
    criterion_assessments: dict,
    existing: dict | None = None,
    on_diagnosis_done: Callable[[dict], None] | None = None,
) -> dict:
    """Synthesize each assessed diagnosis, one thread per diagnosis."""
    return run_per_diagnosis(
        pending=[d for d in criterion_assessments if d not in (existing or {})],
        existing=existing,
        work=lambda diagnosis: _synthesize_diagnosis(
            narrative, diagnosis, criterion_assessments[diagnosis]["criteria"]
        ),
        on_done=on_diagnosis_done,
        label="Synthesis",
    )

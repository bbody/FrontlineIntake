import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client
from app.pipeline.evidence import EvidenceIndex, index_evidence, retry_on_invalid_evidence

logger = logging.getLogger(__name__)


class SymptomDetails(BaseModel):
    symptom: str
    assessment: Literal[
        "supported",
        "ambiguous",
        "unsupported",
        "contradictory",
        "missing",
    ]
    description: str
    temporal_characteristics: str | None
    severity: str | None
    context: str | None
    functional_impairment: str | None
    evidence: list[str]
    missing_information: list[str]


class SymptomDetailsIndexed(SymptomDetails):
    evidence_index: list[EvidenceIndex]


symptom_details_instructions = """
You are investigating a potential presenting symptom identified
from a patient's self-reported psychiatric intake narrative.

The symptom was identified during a previous extraction stage.
Its presence has not necessarily been established.

Your task is to independently investigate the proposed symptom
using the original patient narrative as the source of evidence.

The purpose of this assessment is to help a clinician understand
the patient's experiences and identify areas requiring further
clinical investigation.

Do not assume that the proposed symptom is present.

Assessment states:

- supported:
  The narrative provides evidence supporting the presence
  of the proposed symptom.

- ambiguous:
  Relevant evidence exists, but its interpretation is uncertain,
  conflicting, or permits multiple reasonable interpretations,
  including the proposed symptom.

- unsupported:
  Potentially relevant information exists, but it does not
  reasonably justify the proposed symptom interpretation.

- contradictory:
  The narrative provides explicit evidence against the
  presence of the proposed symptom.

- missing:
  The narrative contains no relevant information about
  the proposed symptom.

Extract the following:

- symptom:
  The original symptom name provided.

- assessment:
  The relationship between the available evidence and
  the proposed symptom, using one of the defined assessment states.

- description:
  A concise clinical description of the patient's reported
  experience, explaining the assessment and any important
  qualifications or uncertainties.

- temporal_characteristics:
  Relevant information concerning onset, duration, frequency,
  persistence, progression, recurrence and changes over time.
  Distinguish historical symptoms from currently reported symptoms.

- severity:
  Information concerning the reported intensity or severity
  of the symptom.

- context:
  Relevant circumstances, environments, triggers or situations
  associated with the symptom.

- functional_impairment:
  Reported effects of the symptom on work, education,
  relationships, daily activities or other areas of functioning.

- evidence:
  Verbatim quotations from the original patient narrative
  supporting the assessment and extracted symptom characteristics.

- missing_information:
  Clinically meaningful information that remains unknown
  and would help clarify or characterise the proposed symptom.

Assessment rules:

- Focus exclusively on the specified symptom.
- Independently evaluate the proposed symptom rather than
  attempting to confirm the previous extraction.
- Distinguish explicitly reported experiences from clinical
  interpretations.
- Distinguish subjective patient experiences from objectively
  observed clinical signs.
- Do not describe a clinical sign as objectively established
  based solely on the patient's subjective experience.
- Use standardised clinical terminology where appropriate
  without overstating what the patient has reported.
- Distinguish information about the overall clinical presentation
  from information specific to the proposed symptom.
- Do not attribute general onset, duration, frequency, severity,
  progression or functional impairment to a specific symptom
  unless the narrative supports that relationship.
- Do not assume that details about one symptom apply to another.
- Do not infer causal relationships without supporting evidence.
- Do not confuse missing information with evidence of absence.
- Do not classify a supported symptom as ambiguous solely
  because some of its characteristics remain unknown.
- Do not identify or suggest psychiatric diagnoses.
- Do not evaluate whether DSM diagnostic criteria are satisfied.
- Do not invent missing clinical information.
- Preserve the supplied symptom name without renaming it.
- When general clinical information may relate to the proposed
  symptom but the relationship is uncertain, preserve that
  information with an explicit qualification rather than
  presenting the relationship as established.

Evidence rules:

- Treat the original patient narrative as raw source text.
- Evidence must consist exclusively of exact, contiguous
  substrings of the original narrative.
- Copy evidence character for character, including all
  punctuation, whitespace and formatting characters.
- Preserve Markdown formatting characters, including
  asterisks, underscores and backticks.
- Preserve the original apostrophes, quotation marks,
  hyphens, dashes and ellipses.
- Do not interpret, render or remove formatting.
- Do not correct spelling, grammar or punctuation.
- Do not paraphrase, summarise or alter quotations.
- Do not add surrounding quotation marks unless they
  are present in the original narrative.
- Every evidence excerpt must pass an exact substring
  matching check against the original narrative.
- Include relevant supporting and contradictory evidence.
- Include evidence for the extracted symptom characteristics,
  not only the presence of the symptom.
- Prefer short, focused excerpts while preserving sufficient
  context to avoid misrepresenting the patient's meaning.
- Do not combine non-contiguous passages.
- Avoid duplicate or unnecessarily overlapping excerpts.
- Return an empty evidence list when no relevant evidence exists.
Missing information rules:

- Identify clinically meaningful gaps specific to the
  proposed symptom.
- Focus on information that would help clarify the symptom's
  presence, characteristics or clinical significance.
- Identify uncertainties that cannot be resolved using
  the available narrative.
- Do not mechanically list every unavailable field.
- Do not repeat information already established in the narrative.
- Do not generate follow-up questions at this stage.

Output rules:

- Be concise and clinically informative.
- Avoid unnecessary repetition between fields.
- Use null for unavailable scalar fields and empty lists for
  unavailable list fields.

Return the structured symptom assessment.
"""



def extract_symptom_details(narrative: str, symptom: str) -> SymptomDetailsIndexed:
    request = {
        "model": settings.openai_model,
        "instructions": symptom_details_instructions,
        "input": f"""
Symptom to investigate:
{symptom}

Patient narrative:
{narrative}
""",
        "text_format": SymptomDetails,
    }
    with artifacts.record_call(["02_symptom_details", symptom], request) as call:
        response = call.response = get_client().responses.parse(**request)

    details = response.output_parsed

    if details is None:
        raise ValueError("Unable to extract symptom details")

    # Validate symptom name
    if details.symptom != symptom:
        raise ValueError("Symptom name changed in model output")

    # Validate consistency between assessment and evidence
    if details.assessment == "missing" and details.evidence:
        raise ValueError("Assessment 'missing' contains evidence")

    if details.assessment != "missing" and not details.evidence:
        raise ValueError("Assessment has no evidence")

    # Validate and index evidence (raises RetryableError for invented quotations)
    original_evidence, evidence_index = index_evidence(narrative, details.evidence)

    output = details.model_dump()
    output["evidence"] = original_evidence

    return SymptomDetailsIndexed(**output, evidence_index=evidence_index)


def analyze_symptoms(narrative: str, symptoms: list[str]) -> list[dict]:
    """Investigate each symptom against the narrative; returns JSON-serialisable dicts."""
    logger.info("Analyzing %d symptoms", len(symptoms))
    started = time.monotonic()

    with ThreadPoolExecutor(max_workers=settings.llm_max_workers) as executor:
        futures = [
            artifacts.submit(executor, retry_on_invalid_evidence, extract_symptom_details, narrative, symptom)
            for symptom in symptoms
        ]
        results = [future.result() for future in futures]

    logger.info("Analyzed %d symptoms in %.1fs", len(results), time.monotonic() - started)
    return [result.model_dump() for result in results]

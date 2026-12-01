import logging
import time

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client


logger = logging.getLogger(__name__)


class SymptomExtraction(BaseModel):
    symptoms: list[str]


symptom_extraction_instructions = """
You are extracting potential presenting symptoms from a
patient's self-reported psychiatric intake narrative.

Identify all reported experiences that may represent
clinically relevant psychiatric symptoms.

The patient may describe their experiences using everyday
language. Translate these descriptions into standardised
clinical terminology consistent with the DSM-5-TR where
appropriate and supported by the narrative.

Rules:
- Include cognitive, emotional, behavioural, and physical symptoms.
- Include reported somatic and physiological symptoms without
  assuming a psychological cause.
- Preserve clinically distinct physical symptoms even when
  they may share an underlying cause.
- Use concise, clinically meaningful symptom names.
- Prefer standard clinical terminology where appropriate.
- Preserve the clinical meaning of the original description.
- Do not use clinical terminology that implies more than
  the patient has reported.
- Include distinct symptoms separately.
- When multiple descriptions correspond to the same symptom
  concept, consolidate them into a single symptom.
- Preserve clinically distinct symptoms even when they are related.
- Include plausible symptoms supported by the narrative,
  even when their presence is not conclusively established.
- Do not invent symptoms unsupported by the narrative.
- Do not identify or suggest psychiatric diagnoses.
- Do not include symptoms explicitly reported as absent.
- Do not include onset, duration, severity, or supporting explanations.
- Do not include medical history, family history, or life events
  as symptoms.
- Avoid duplicates.

Return all identified potential symptoms.
"""


def extract_symptoms(narrative: str) -> list[str]:
    logger.info("Extracting symptoms with %s", settings.openai_model)
    started = time.monotonic()
    request = {
        "model": settings.openai_model,
        "instructions": symptom_extraction_instructions,
        "input": narrative,
        "text_format": SymptomExtraction,
    }
    with artifacts.record_call(["01_symptoms"], request) as call:
        response = call.response = get_client().responses.parse(**request)

    if response.output_parsed is None:
        logger.error("OpenAI returned no parsed symptoms")
        raise ValueError("Unable to extract symptoms")

    symptoms = response.output_parsed.symptoms
    logger.info("Extracted %d symptoms in %.1fs", len(symptoms), time.monotonic() - started)
    return symptoms

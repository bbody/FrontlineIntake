import csv
import json
import logging
import time
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.core.config import settings
from app.pipeline import artifacts
from app.pipeline.client import get_client

logger = logging.getLogger(__name__)

POSSIBLE_DIAGNOSES_FILE = Path(__file__).parent / "possible_diagnoses.csv"


class DiagnosisProbability(BaseModel):
    diagnosis: str
    probability: float | None
    status: str


class PreliminaryDiagnosis(BaseModel):
    preliminary_diagnosis: str | None
    preliminary_diagnosis_probability: float | None
    diagnosis_probabilities: list[DiagnosisProbability]


@lru_cache
def load_possible_diagnoses() -> list[str]:
    with POSSIBLE_DIAGNOSES_FILE.open(encoding="utf-8", newline="") as f:
        return sorted({row["diagnosis"].strip() for row in csv.DictReader(f) if row["diagnosis"].strip()})


preliminary_diagnosis_instructions = """
Based on the patient's original narrative and preliminary
symptom assessments, is {diagnosis} a plausible diagnostic
possibility that warrants further clinical investigation?

Consider:
- Presenting symptoms and their characteristics.
- Onset, duration, frequency and progression.
- Severity and functional impairment.
- Relevant clinical and personal context.
- Supporting and contradictory clinical evidence.

Treat the symptom assessments as preliminary interpretations
rather than established clinical findings.

Use the original patient narrative as the primary source
of evidence.

Do not require all diagnostic criteria to be satisfied
for a diagnosis to warrant further investigation.

Do not treat missing information as evidence against
the diagnosis.

Assess this diagnosis independently of other potential
diagnoses.

The purpose is to identify diagnostic candidates for
subsequent detailed DSM-5-TR criteria assessment,
not to establish a definitive diagnosis.
"""



def assess_preliminary_diagnoses(
    narrative: str,
    symptom_details: list[dict],
    possible_diagnoses: list[str] | None = None,
) -> dict:
    if possible_diagnoses is None:
        possible_diagnoses = load_possible_diagnoses()

    logger.info("Assessing %d possible diagnoses", len(possible_diagnoses))
    started = time.monotonic()

    payload = {
        "patient_narrative": narrative,
        # Text positions are only useful for display, not for the model.
        "symptom_assessments": [
            {key: value for key, value in details.items() if key != "evidence_index"}
            for details in symptom_details
        ],
    }

    diagnosis_map = {
        f"diagnosis_{index}": diagnosis
        for index, diagnosis in enumerate(possible_diagnoses)
    }

    diagnosis_order = {
        diagnosis: index
        for index, diagnosis in enumerate(possible_diagnoses)
    }

    questions = [
        {
            "type": "predicate",
            "name": name,
            "instructions": preliminary_diagnosis_instructions.format(diagnosis=diagnosis),
        }
        for name, diagnosis in diagnosis_map.items()
    ]

    request = {
        "model": settings.openai_decision_model,
        "input": json.dumps(payload, ensure_ascii=False),
        "questions": questions,
    }
    with artifacts.record_call(["03_preliminary_diagnosis"], request) as call:
        response = call.response = get_client().decisions.create(**request)

    results = []

    for answer in response.answers:
        results.append({
            "diagnosis": diagnosis_map[answer.name],
            "probability": (
                answer.probability
                if answer.type == "predicate"
                else None
            ),
            "status": answer.type,
        })

    # Validate that every diagnosis was assessed exactly once
    returned_names = [answer.name for answer in response.answers]

    if (
        len(returned_names) != len(diagnosis_map)
        or set(returned_names) != set(diagnosis_map)
    ):
        raise ValueError("Incomplete diagnostic assessment")

    # Sort by descending probability, then original diagnosis order
    results.sort(
        key=lambda item: (
            -item["probability"]
            if item["probability"] is not None
            else float("inf"),
            diagnosis_order[item["diagnosis"]],
        )
    )

    # Identify the highest-rated diagnosis
    preliminary_diagnosis = (
        results[0]["diagnosis"]
        if results and results[0]["probability"] is not None
        else None
    )

    logger.info("Assessed %d diagnoses in %.1fs", len(results), time.monotonic() - started)

    return {
        "preliminary_diagnosis": preliminary_diagnosis,
        "preliminary_diagnosis_probability": (
            results[0]["probability"] if results else None
        ),
        "diagnosis_probabilities": results,
    }

"""Realistic stage results and a way to run the Celery task with the OpenAI stages mocked."""

from unittest.mock import MagicMock, patch

from app.models import Patient
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.worker import tasks

GAD = "Generalized Anxiety Disorder"
ADJ = "Adjustment Disorder"


def make_patient(factory, notes: str = "notes") -> int:
    with factory() as session:
        patient = Patient(presenting_notes=notes)
        session.add(patient)
        session.commit()
        return patient.id


def symptom_detail(name: str = "Guilt", assessment: str = "supported") -> dict:
    return {
        "symptom": name,
        "assessment": assessment,
        "description": f"{name} described.",
        "temporal_characteristics": None,
        "severity": "moderate",
        "context": "work",
        "functional_impairment": None,
        "evidence": ["quote"],
        "missing_information": ["when did it start?"],
        "evidence_index": [{"start": 0, "end": 5}],
    }


def preliminary_result(**probabilities: float) -> dict:
    """Keyword names use underscores for spaces, e.g. Adjustment_Disorder=0.9."""
    ranked = sorted(
        ((name.replace("_", " "), p) for name, p in probabilities.items()), key=lambda item: -item[1]
    )
    items = [{"diagnosis": name, "probability": p, "status": "predicate"} for name, p in ranked]
    return {
        "preliminary_diagnosis": items[0]["diagnosis"] if items else None,
        "preliminary_diagnosis_probability": items[0]["probability"] if items else None,
        "diagnosis_probabilities": items,
    }


def criteria_for(diagnosis: str, status: str = "supported") -> dict:
    return {
        "criteria": {
            criterion_id: {
                "criterion_name": criterion["name"],
                "clinical_assessment": "x",
                "temporal_assessment": None,
                "evidence": [],
                "missing_information": [],
                "assessment": status,
                "evidence_index": [],
            }
            for criterion_id, criterion in DSM_DIAGNOSTIC_FRAMEWORK[diagnosis]["criteria"].items()
        }
    }


def synthesis_for(diagnosis: str, summary: str = "Summary.") -> dict:
    return {
        "rule_results": {"diagnosis": {"name": diagnosis, "assessment": "unresolved"}},
        "temporal_relationships": [],
        "criterion_relationships": [],
        "qualification_assessments": [],
        "clinical_summary": summary,
        "assessment": "partially_supported",
    }


def run_task(factory, patient_id: int, **overrides) -> dict[str, MagicMock]:
    """Run the task once with every OpenAI stage mocked. Pass stage=value to override a result."""
    defaults = {
        "extract_symptoms": ["Guilt"],
        "analyze_symptoms": [symptom_detail("Guilt")],
        "assess_preliminary_diagnoses": preliminary_result(**{GAD.replace(" ", "_"): 0.9}),
        "assess_criteria": {GAD: criteria_for(GAD)},
        "synthesize_diagnoses": {GAD: synthesis_for(GAD)},
        "ensure_comparative": None,
    }
    defaults.update(overrides)

    mocks: dict[str, MagicMock] = {}
    patches = [patch.object(tasks, name, return_value=value) for name, value in defaults.items()]
    try:
        for (name, _), p in zip(defaults.items(), patches):
            mocks[name] = p.start()
        return_value = tasks.process_patient.apply(args=[patient_id])
        mocks["result"] = return_value  # type: ignore[assignment]
    finally:
        for p in patches:
            p.stop()
    return mocks

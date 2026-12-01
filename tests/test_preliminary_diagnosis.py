import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.models import Patient
from app.pipeline import preliminary_diagnosis as pd_
from app.repositories import results
from tests.helpers import make_patient, preliminary_result, run_task, symptom_detail


def answer(name: str, probability: float | None, type_: str = "predicate"):
    return SimpleNamespace(name=name, probability=probability, type=type_)


def fake_client(answers) -> MagicMock:
    client = MagicMock()
    client.decisions.create.return_value = SimpleNamespace(answers=answers)
    return client


def test_load_possible_diagnoses() -> None:
    diagnoses = pd_.load_possible_diagnoses()
    assert "Schizophrenia" in diagnoses
    assert diagnoses == sorted(diagnoses)


def test_assess_ranks_by_probability() -> None:
    answers = [answer("diagnosis_0", 0.2), answer("diagnosis_1", 0.9), answer("diagnosis_2", 0.9)]
    client = fake_client(answers)
    details = [{"symptom": "Guilt", "evidence_index": [{"start": 0, "end": 3}]}]
    with patch.object(pd_, "get_client", return_value=client):
        result = pd_.assess_preliminary_diagnoses("notes", details, ["A", "B", "C"])

    # Ties keep the original diagnosis order.
    assert [r["diagnosis"] for r in result["diagnosis_probabilities"]] == ["B", "C", "A"]
    assert result["preliminary_diagnosis"] == "B"
    assert result["preliminary_diagnosis_probability"] == 0.9

    payload = json.loads(client.decisions.create.call_args.kwargs["input"])
    assert payload["patient_narrative"] == "notes"
    assert "evidence_index" not in payload["symptom_assessments"][0]
    assert len(client.decisions.create.call_args.kwargs["questions"]) == 3


def test_assess_rejects_incomplete_answers() -> None:
    client = fake_client([answer("diagnosis_0", 0.5)])
    with patch.object(pd_, "get_client", return_value=client):
        with pytest.raises(ValueError):
            pd_.assess_preliminary_diagnoses("notes", [], ["A", "B"])


def test_task_stores_preliminary_diagnosis(session_factory) -> None:
    patient_id = make_patient(session_factory)
    stored = preliminary_result(Adjustment_Disorder=0.8, Schizophrenia=0.8, Specific_Phobia=0.1)
    mocks = run_task(session_factory, patient_id, assess_preliminary_diagnoses=stored,
                     assess_criteria={}, synthesize_diagnoses={})
    mocks["assess_preliminary_diagnoses"].assert_called_once_with("notes", [symptom_detail("Guilt")])
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        # Same shape and the same order (including ties) as the pipeline produced.
        assert results.get_preliminary(session, patient) == stored

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import app.models  # noqa: F401
from app.models import Patient
from app.pipeline.symptoms import SymptomExtraction, extract_symptoms
from app.repositories import results
from app.worker import tasks
from tests.helpers import make_patient, run_task, symptom_detail


def fake_client(parsed: SymptomExtraction | None) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=parsed)
    return client


def test_extract_symptoms_returns_list() -> None:
    client = fake_client(SymptomExtraction(symptoms=["Insomnia", "Low mood"]))
    with patch("app.pipeline.symptoms.get_client", return_value=client):
        assert extract_symptoms("I can't sleep") == ["Insomnia", "Low mood"]
    assert client.responses.parse.call_args.kwargs["input"] == "I can't sleep"


def test_extract_symptoms_raises_when_unparsed() -> None:
    with patch("app.pipeline.symptoms.get_client", return_value=fake_client(None)):
        with pytest.raises(ValueError):
            extract_symptoms("notes")


def test_task_stores_symptoms(session_factory) -> None:
    patient_id = make_patient(session_factory)
    mocks = run_task(session_factory, patient_id, extract_symptoms=["Insomnia"],
                     analyze_symptoms=[symptom_detail("Insomnia")])
    mocks["extract_symptoms"].assert_called_once_with("notes")
    mocks["analyze_symptoms"].assert_called_once_with("notes", ["Insomnia"])
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        assert results.get_symptoms(session, patient) == ["Insomnia"]
        assert patient.status == "processed"


def test_task_skips_existing_symptoms(session_factory) -> None:
    patient_id = make_patient(session_factory)
    with session_factory() as session:
        results.save_symptoms(session, session.get(Patient, patient_id), ["Guilt"])
        session.commit()
    mocks = run_task(session_factory, patient_id)
    mocks["extract_symptoms"].assert_not_called()


def test_task_handles_no_symptoms_found(session_factory) -> None:
    patient_id = make_patient(session_factory)
    mocks = run_task(session_factory, patient_id, extract_symptoms=[], analyze_symptoms=[])
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        assert results.get_symptoms(session, patient) == []  # done, not "not run"
        assert results.get_symptom_details(session, patient) == []
    # A second run does not extract again.
    run_task(session_factory, patient_id, extract_symptoms=["Should not be used"])


def test_task_marks_failed(session_factory) -> None:
    patient_id = make_patient(session_factory)
    with patch.object(tasks, "extract_symptoms", side_effect=ValueError("boom")):
        result = tasks.process_patient.apply(args=[patient_id])
    assert result.failed()
    with session_factory() as session:
        assert session.get(Patient, patient_id).status == "failed"

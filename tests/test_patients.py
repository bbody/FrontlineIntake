from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


def test_create_and_get_patient(client: TestClient, enqueue: MagicMock) -> None:
    response = client.post("/api/v1/patients", json={"presenting_notes": "Chest pain"})
    assert response.status_code == 201
    patient_id = response.json()["id"]
    enqueue.assert_called_once_with(patient_id)

    response = client.get(f"/api/v1/patients/{patient_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == patient_id
    assert body["presenting_notes"] == "Chest pain"
    assert body["status"] == "pending"
    assert body["symptoms"] is None
    assert "created_at" in body


def test_get_missing_patient(client: TestClient) -> None:
    assert client.get("/api/v1/patients/999").status_code == 404


def test_create_requires_notes(client: TestClient, enqueue: MagicMock) -> None:
    assert client.post("/api/v1/patients", json={}).status_code == 422
    enqueue.assert_not_called()


def test_retry_resets_and_enqueues(client: TestClient, enqueue: MagicMock) -> None:
    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    enqueue.reset_mock()

    response = client.post(f"/api/v1/patients/{patient_id}/retry")
    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    enqueue.assert_called_once_with(patient_id)


def test_retry_missing_patient(client: TestClient, enqueue: MagicMock) -> None:
    assert client.post("/api/v1/patients/999/retry").status_code == 404
    enqueue.assert_not_called()


def test_retry_keeps_completed_stages(client: TestClient, enqueue: MagicMock) -> None:
    from app.db.session import get_db
    from app.main import app
    from app.models import Patient
    from app.repositories import results

    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    session = next(app.dependency_overrides[get_db]())
    patient = session.get(Patient, patient_id)
    results.save_symptoms(session, patient, ["Guilt"])
    patient.status = "failed"
    session.commit()

    body = client.post(f"/api/v1/patients/{patient_id}/retry").json()
    assert body["status"] == "pending"
    assert body["symptoms"] == ["Guilt"]


def test_submit_followup_answers_over_the_api(client: TestClient, enqueue: MagicMock) -> None:
    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    _set_status(client, patient_id, "processed")
    source = {"stage": "symptom_details", "symptom": "Guilt"}

    response = client.post(
        f"/api/v1/patients/{patient_id}/followup-answers",
        json=[{"question": "When?", "source": source, "text": "Five months ago."}],
    )
    assert response.status_code == 200
    assert response.json() == [{"question": "When?", "source": source, "answer": "Five months ago."}]
    assert client.get(f"/api/v1/patients/{patient_id}").json()["followup_questions"] == response.json()

    # Retrying keeps the answer, and the endpoint for storing ticked questions is gone.
    client.post(f"/api/v1/patients/{patient_id}/retry")
    assert client.get(f"/api/v1/patients/{patient_id}").json()["followup_questions"][0]["answer"] == "Five months ago."
    assert client.put(f"/api/v1/patients/{patient_id}/followup-questions", json=[]).status_code == 405

    assert client.post("/api/v1/patients/999/followup-answers", json=[]).status_code == 404


def _make_diagnosis_question(client: TestClient, patient_id: int, status: str = "processed") -> dict:
    """A patient with an assessed diagnosis and a ticked question about its criterion A."""
    from app.db.session import get_db
    from app.main import app
    from app.models import Patient
    from app.repositories import results
    from tests.helpers import GAD, criteria_for

    session = next(app.dependency_overrides[get_db]())
    patient = session.get(Patient, patient_id)
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    patient.status = status
    session.commit()
    return {"stage": "criteria_assessment", "diagnosis": GAD, "criterion_id": "A"}


def test_submitting_an_answer_starts_recomputing(client: TestClient, enqueue: MagicMock) -> None:
    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    source = _make_diagnosis_question(client, patient_id)
    enqueue.reset_mock()

    response = client.post(
        f"/api/v1/patients/{patient_id}/followup-answers",
        json=[{"question": "How long?", "source": source, "text": "Six months."}],
    )
    assert response.status_code == 200
    assert client.get(f"/api/v1/patients/{patient_id}").json()["status"] == "recomputing"
    enqueue.assert_called_once_with(patient_id)

    # While it is recomputing, retrying is refused.
    assert client.post(f"/api/v1/patients/{patient_id}/retry").status_code == 409


@pytest.mark.parametrize("current", ["pending", "processing", "recomputing", "failed"])
def test_answers_are_only_accepted_once_the_patient_is_processed(
    client: TestClient, enqueue: MagicMock, current: str
) -> None:
    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    source = _make_diagnosis_question(client, patient_id, status=current)
    enqueue.reset_mock()

    response = client.post(
        f"/api/v1/patients/{patient_id}/followup-answers",
        json=[{"question": "How long?", "source": source, "text": "Six months."}],
    )
    assert response.status_code == 409
    assert current in response.json()["detail"]
    enqueue.assert_not_called()
    body = client.get(f"/api/v1/patients/{patient_id}").json()
    assert body["status"] == current  # unchanged
    assert body["followup_questions"] == []  # nothing was saved


def test_answers_to_symptom_questions_do_not_recompute(client: TestClient, enqueue: MagicMock) -> None:
    patient_id = client.post("/api/v1/patients", json={"presenting_notes": "Notes"}).json()["id"]
    _make_diagnosis_question(client, patient_id)
    source = {"stage": "symptom_details", "symptom": "Guilt"}
    enqueue.reset_mock()

    client.post(
        f"/api/v1/patients/{patient_id}/followup-answers",
        json=[{"question": "When?", "source": source, "text": "Five months ago."}],
    )
    enqueue.assert_not_called()
    assert client.get(f"/api/v1/patients/{patient_id}").json()["status"] == "processed"


def _set_status(client: TestClient, patient_id: int, status: str) -> None:
    from app.db.session import get_db
    from app.main import app
    from app.models import Patient

    session = next(app.dependency_overrides[get_db]())
    session.get(Patient, patient_id).status = status
    session.commit()

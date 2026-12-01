import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.models import Patient
from app.pipeline import criteria as c
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.repositories import results
from tests.helpers import criteria_for, make_patient, run_task

NARRATIVE = "I feel guilty all the time."
GAD = "Generalized Anxiety Disorder"
ADJ = "Adjustment Disorder"


def prelim(**probabilities: float | None) -> dict:
    return {
        "diagnosis_probabilities": [
            {"diagnosis": name.replace("_", " "), "probability": p, "status": "predicate"}
            for name, p in probabilities.items()
        ]
    }


def assessment(**overrides) -> c.CriterionAssessment:
    data = dict(
        clinical_assessment="Reports guilt.",
        temporal_assessment=None,
        evidence=["I feel guilty"],
        missing_information=[],
        assessment="supported",
    )
    data.update(overrides)
    return c.CriterionAssessment(**data)


def fake_client(parsed) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=parsed)
    return client


def test_eligible_diagnoses_filters_threshold_and_framework() -> None:
    result = c.eligible_diagnoses(
        {
            "diagnosis_probabilities": [
                {"diagnosis": GAD, "probability": 0.9, "status": "predicate"},
                {"diagnosis": ADJ, "probability": 0.4, "status": "predicate"},
                {"diagnosis": "Schizophrenia", "probability": 0.99, "status": "predicate"},
                {"diagnosis": "Major Depressive Disorder", "probability": None, "status": "x"},
            ]
        },
        threshold=0.5,
    )
    assert result == [GAD]  # Schizophrenia has no criteria table


def test_assess_single_criterion_indexes_evidence() -> None:
    with patch.object(c, "get_client", return_value=fake_client(assessment())):
        result = c.assess_single_criterion(NARRATIVE, GAD, "A")
    assert (result.evidence_index[0].start, result.evidence_index[0].end) == (0, 13)


def test_assess_criteria_one_thread_per_diagnosis_and_saves_progress() -> None:
    threads: set[str] = set()

    def fake_single(narrative, diagnosis, criterion_id):
        threads.add(f"{diagnosis}:{threading.current_thread().name}")
        return c.CriterionAssessmentIndexed(**assessment().model_dump(), evidence_index=[])

    saved: list[dict] = []
    with patch.object(c, "assess_single_criterion", side_effect=fake_single):
        result = c.assess_criteria(
            NARRATIVE,
            {
                "diagnosis_probabilities": [
                    {"diagnosis": GAD, "probability": 0.9, "status": "predicate"},
                    {"diagnosis": ADJ, "probability": 0.8, "status": "predicate"},
                ]
            },
            on_diagnosis_done=saved.append,
        )

    assert set(result) == {GAD, ADJ}
    assert set(result[GAD]["criteria"]) == set(DSM_DIAGNOSTIC_FRAMEWORK[GAD]["criteria"])
    assert result[GAD]["criteria"]["A"]["criterion_name"] == "Excessive anxiety and worry"
    # Each diagnosis ran entirely on one thread.
    for diagnosis in (GAD, ADJ):
        assert len({t for t in threads if t.startswith(diagnosis)}) == 1
    assert [len(s) for s in saved] == [1, 2]


def test_assess_criteria_skips_existing_and_keeps_progress_on_failure() -> None:
    existing = {GAD: {"criteria": {}}}
    probs = {
        "diagnosis_probabilities": [
            {"diagnosis": GAD, "probability": 0.9, "status": "predicate"},
            {"diagnosis": ADJ, "probability": 0.8, "status": "predicate"},
        ]
    }

    # Only ADJ is pending; make it fail.
    with patch.object(c, "assess_single_criterion", side_effect=RuntimeError("boom")) as single:
        with pytest.raises(RuntimeError):
            c.assess_criteria(NARRATIVE, probs, existing=existing)
    assert all(call.args[1] == ADJ for call in single.call_args_list)

    # Nothing pending -> no calls at all.
    with patch.object(c, "assess_single_criterion") as single:
        result = c.assess_criteria(NARRATIVE, probs, existing={GAD: {}, ADJ: {}})
    single.assert_not_called()
    assert set(result) == {GAD, ADJ}


def test_task_stores_criterion_assessments(session_factory) -> None:
    patient_id = make_patient(session_factory)
    stored = {GAD: criteria_for(GAD, "partially_supported")}
    mocks = run_task(session_factory, patient_id, assess_criteria=stored, synthesize_diagnoses={})
    assert mocks["assess_criteria"].call_args.kwargs["existing"] == {}
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        assert results.get_criteria(session, patient) == stored

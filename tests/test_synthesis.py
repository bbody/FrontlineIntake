import json
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.models import Patient
from app.pipeline import evidence, synthesis as sy
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.pipeline.rules import evaluate_rules_detailed
from app.repositories import results
from tests.helpers import make_patient, run_task, synthesis_for

NARRATIVE = "I feel guilty all the time."
GAD = "Generalized Anxiety Disorder"
ADJ = "Adjustment Disorder"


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


def llm_output(evidence_quotes=("I feel guilty",)) -> sy.DiagnosticSynthesis:
    return sy.DiagnosticSynthesis(
        temporal_relationships=[],
        criterion_relationships=[
            sy.CriterionRelationship(
                clinical_assessment="Guilt relates to A.",
                evidence=list(evidence_quotes),
                missing_information=[],
                criterion_ids=["A"],
            )
        ],
        qualification_assessments=[],
        clinical_summary="Summary.",
        assessment="partially_supported",
    )


def fake_client(parsed) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=parsed)
    return client


def test_rules_all_supported_vs_contradictory() -> None:
    rules = DSM_DIAGNOSTIC_FRAMEWORK[ADJ]["rules"]
    ids = DSM_DIAGNOSTIC_FRAMEWORK[ADJ]["criteria"]
    supported = evaluate_rules_detailed(rules, {c: "supported" for c in ids})
    contradictory = evaluate_rules_detailed(rules, {c: "contradictory" for c in ids})
    assert any(r["assessment"] == "supported" for r in supported.values())
    assert any(r["assessment"] == "contradictory" for r in contradictory.values())


def test_synthesize_single_diagnosis_sends_rules_and_indexes_evidence() -> None:
    client = fake_client(llm_output())
    with patch.object(sy, "get_client", return_value=client):
        result = sy.synthesize_single_diagnosis(NARRATIVE, GAD, criteria_for(GAD)["criteria"])

    payload = json.loads(client.responses.parse.call_args.kwargs["input"])
    assert payload["diagnosis"] == GAD
    assert set(payload["rule_results"]) == set(DSM_DIAGNOSTIC_FRAMEWORK[GAD]["rules"])
    assert "evidence_index" not in json.dumps(payload["criteria"])

    finding = result["criterion_relationships"][0]
    assert finding["evidence_index"] == [{"start": 0, "end": 13}]
    assert result["clinical_summary"] == "Summary."
    # Stored shape validates against the API model.
    sy.DiagnosisSynthesis(**result)


def test_synthesize_single_diagnosis_rejects_invented_evidence() -> None:
    with patch.object(sy, "get_client", return_value=fake_client(llm_output(("invented",)))):
        with pytest.raises(evidence.RetryableError):
            sy.synthesize_single_diagnosis(NARRATIVE, GAD, criteria_for(GAD)["criteria"])


def test_synthesize_diagnoses_threads_resume_and_progress() -> None:
    threads: dict[str, str] = {}

    def fake_single(narrative, diagnosis, criteria):
        threads[diagnosis] = threading.current_thread().name
        return {"clinical_summary": diagnosis}

    saved: list[dict] = []
    assessments = {GAD: criteria_for(GAD), ADJ: criteria_for(ADJ)}
    with patch.object(sy, "synthesize_single_diagnosis", side_effect=fake_single) as single:
        result = sy.synthesize_diagnoses(
            NARRATIVE,
            assessments,
            existing={GAD: {"clinical_summary": "done"}},
            on_diagnosis_done=saved.append,
        )

    assert [call.args[1] for call in single.call_args_list] == [ADJ]  # GAD not repeated
    assert result[GAD] == {"clinical_summary": "done"}
    assert result[ADJ] == {"clinical_summary": ADJ}
    assert len(saved) == 1 and set(saved[0]) == {GAD, ADJ}


def test_task_stores_synthesis(session_factory) -> None:
    patient_id = make_patient(session_factory)
    stored = {GAD: synthesis_for(GAD, "ok")}
    mocks = run_task(session_factory, patient_id, synthesize_diagnoses=stored)
    assert mocks["synthesize_diagnoses"].call_args.kwargs["existing"] == {}
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        assert results.get_synthesis(session, patient) == stored

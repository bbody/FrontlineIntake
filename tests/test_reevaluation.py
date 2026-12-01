import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select

from app.models import (
    CandidateDiagnosis,
    CriterionAssessmentRecord,
    DiagnosisSynthesisRecord,
    FollowUpAnswer,
    Patient,
)
from app.pipeline import criteria as criteria_module
from app.pipeline import synthesis as synthesis_module
from app.pipeline.criteria import CriterionAssessment
from app.pipeline.follow_up import DOCTORS_NOTES_FIELD, FOLLOW_UP_NOTE
from app.repositories import followups, results
from app.repositories.versioning import history
from app.services import reevaluation
from tests.helpers import GAD, criteria_for, make_patient, synthesis_for
from tests.test_synthesis import llm_output

NARRATIVE = "I feel guilty all the time."
SOURCE_A = {"stage": "criteria_assessment", "diagnosis": GAD, "criterion_id": "A"}
SOURCE_RULE = {"stage": "diagnostic_synthesis", "diagnosis": GAD, "finding_type": "qualification_assessments", "rule_id": "diagnosis"}
SOURCE_SYMPTOM = {"stage": "symptom_details", "symptom": "Guilt"}
QUESTION = "How long has the worry lasted?"
ANSWER = "About six months, most days."


@pytest.fixture
def session(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture
def patient(session, session_factory) -> Patient:
    patient = session.get(Patient, make_patient(session_factory, NARRATIVE))
    criteria = criteria_for(GAD)
    criteria["criteria"]["A"]["assessment"] = "partially_supported"
    results.save_criteria(session, patient, {GAD: criteria})
    results.save_synthesis(session, patient, {GAD: synthesis_for(GAD, "Before the answer.")})
    session.commit()
    return patient


def answer(session, patient, source, question=QUESTION, text=ANSWER) -> None:
    followups.save_answers(session, patient, [{"question": question, "source": source, "text": text}])
    session.commit()


def new_assessment(status: str) -> SimpleNamespace:
    result = CriterionAssessment(
        clinical_assessment="Now clear.",
        temporal_assessment="Six months.",
        evidence=[],
        missing_information=[],
        assessment=status,
    )
    return SimpleNamespace(model_dump=lambda: {**result.model_dump(), "evidence_index": []})


def run(session, patient, status: str):
    with (
        patch.object(reevaluation, "assess_single_criterion", return_value=new_assessment(status)) as assess,
        patch.object(reevaluation, "synthesize_single_diagnosis", return_value=synthesis_for(GAD, "After.")) as synth,
    ):
        reevaluation.reevaluate(session, patient)
    return assess, synth


def test_answer_is_added_to_the_criterion_call_and_the_synthesis_when_status_changes(session, patient) -> None:
    answer(session, patient, SOURCE_A)
    assess, synth = run(session, patient, "supported")

    # The criterion is assessed again with the doctor's notes.
    assess.assert_called_once_with(NARRATIVE, GAD, "A", [{"question": QUESTION, "answer": ANSWER}])
    # The status changed, so the synthesis runs again, also with the notes and the new criterion.
    args = synth.call_args.args
    assert args[:2] == (NARRATIVE, GAD)
    assert args[2]["A"]["assessment"] == "supported"
    assert args[3] == [{"question": QUESTION, "answer": ANSWER}]

    candidate = session.scalar(select(CandidateDiagnosis))
    versions = history(session, CriterionAssessmentRecord, candidate_id=candidate.id, criterion_id="A")
    assert [(v.version, v.assessment, v.created_by) for v in versions] == [
        (1, "partially_supported", "initial"),
        (2, "supported", "followup"),
    ]
    answer_row = session.scalar(select(FollowUpAnswer))
    assert versions[1].answer_ids == [answer_row.id]
    assert versions[0].answer_ids == []

    syntheses = history(session, DiagnosisSynthesisRecord, candidate_id=candidate.id)
    assert [(s.version, s.clinical_summary, s.created_by) for s in syntheses] == [
        (1, "Before the answer.", "initial"),
        (2, "After.", "followup"),
    ]
    # The new synthesis points at the new criterion version.
    assert versions[1].id in syntheses[1].criterion_assessment_ids
    assert versions[0].id not in syntheses[1].criterion_assessment_ids

    # Done: the answer is marked as used, so nothing is left to recompute.
    assert answer_row.applied_at is not None
    assert followups.candidates_to_recompute(session, patient) == []


def test_synthesis_is_not_rerun_when_the_status_does_not_change(session, patient) -> None:
    answer(session, patient, SOURCE_A)
    assess, synth = run(session, patient, "partially_supported")

    assess.assert_called_once()
    synth.assert_not_called()
    candidate = session.scalar(select(CandidateDiagnosis))
    # A new criterion version is still recorded, and the diagnosis is up to date again.
    assert len(history(session, CriterionAssessmentRecord, candidate_id=candidate.id, criterion_id="A")) == 2
    assert len(history(session, DiagnosisSynthesisRecord, candidate_id=candidate.id)) == 1
    assert followups.candidates_to_recompute(session, patient) == []


def test_an_answer_about_a_rule_reruns_only_the_synthesis(session, patient) -> None:
    answer(session, patient, SOURCE_RULE)
    assess, synth = run(session, patient, "supported")

    assess.assert_not_called()
    synth.assert_called_once()
    assert synth.call_args.args[3] == [{"question": QUESTION, "answer": ANSWER}]


def test_only_criteria_with_answers_are_assessed_again(session, patient) -> None:
    answer(session, patient, SOURCE_A)
    assess, _ = run(session, patient, "supported")
    assert [call.args[2] for call in assess.call_args_list] == ["A"]  # not B, C1, ...


def test_symptom_answers_do_not_trigger_anything(session, patient) -> None:
    answer(session, patient, SOURCE_SYMPTOM)
    assess, synth = run(session, patient, "supported")
    assess.assert_not_called()
    synth.assert_not_called()


def test_a_second_run_does_nothing(session, patient) -> None:
    answer(session, patient, SOURCE_A)
    run(session, patient, "supported")
    assess, synth = run(session, patient, "supported")
    assess.assert_not_called()
    synth.assert_not_called()


def test_earlier_answers_stay_in_the_notes_when_a_new_one_arrives(session, patient) -> None:
    answer(session, patient, SOURCE_A)
    run(session, patient, "supported")

    other = "Has it affected sleep?"
    followups.save_answers(session, patient, [{"question": other, "source": SOURCE_A, "text": "Yes."}])
    session.commit()

    assess, _ = run(session, patient, "supported")
    notes = assess.call_args.args[3]
    assert {"question": QUESTION, "answer": ANSWER} in notes and {"question": other, "answer": "Yes."} in notes


def test_the_task_reevaluates_after_the_normal_stages(session_factory, session, patient) -> None:
    from tests.helpers import run_task

    answer(session, patient, SOURCE_A)
    with (
        patch.object(reevaluation, "assess_single_criterion", return_value=new_assessment("supported")) as assess,
        patch.object(reevaluation, "synthesize_single_diagnosis", return_value=synthesis_for(GAD)),
    ):
        # Every normal stage is already done for this patient, so only the diagnosis with a new answer runs.
        run_task(
            session_factory,
            patient.id,
            extract_symptoms=["Guilt"],
        )
    assess.assert_called_once()


# ---------------------------------------------------- what is sent to the model


def fake_client(parsed) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=parsed)
    return client


def test_criterion_call_includes_the_doctors_notes_only_when_there_are_some() -> None:
    client = fake_client(
        CriterionAssessment(
            clinical_assessment="x", temporal_assessment=None, evidence=[], missing_information=[], assessment="supported"
        )
    )
    notes = [{"question": QUESTION, "answer": ANSWER}]
    with patch.object(criteria_module, "get_client", return_value=client):
        criteria_module.assess_single_criterion(NARRATIVE, GAD, "A", notes)
        with_notes = client.responses.parse.call_args.kwargs
        criteria_module.assess_single_criterion(NARRATIVE, GAD, "A")
        without = client.responses.parse.call_args.kwargs

    assert json.loads(with_notes["input"])[DOCTORS_NOTES_FIELD] == notes
    assert with_notes["instructions"].endswith(FOLLOW_UP_NOTE)
    assert DOCTORS_NOTES_FIELD not in json.loads(without["input"])
    assert FOLLOW_UP_NOTE not in without["instructions"]


def test_synthesis_call_includes_the_doctors_notes_only_when_there_are_some() -> None:
    client = fake_client(llm_output())
    notes = [{"question": QUESTION, "answer": ANSWER}]
    assessments = criteria_for(GAD)["criteria"]
    with patch.object(synthesis_module, "get_client", return_value=client):
        synthesis_module.synthesize_single_diagnosis(NARRATIVE, GAD, assessments, notes)
        with_notes = client.responses.parse.call_args.kwargs
        synthesis_module.synthesize_single_diagnosis(NARRATIVE, GAD, assessments)
        without = client.responses.parse.call_args.kwargs

    assert json.loads(with_notes["input"])[DOCTORS_NOTES_FIELD] == notes
    assert with_notes["instructions"].endswith(FOLLOW_UP_NOTE)
    assert DOCTORS_NOTES_FIELD not in json.loads(without["input"])
    assert FOLLOW_UP_NOTE not in without["instructions"]


def test_the_note_tells_the_model_not_to_quote_the_notes_as_evidence() -> None:
    assert "Never use them as an evidence" in FOLLOW_UP_NOTE

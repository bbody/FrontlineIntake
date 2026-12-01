import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import (
    CandidateDiagnosis,
    CriterionAssessmentRecord,
    DiagnosisSynthesisRecord,
    FollowUpAnswer,
    FollowUpQuestionRecord,
    Patient,
    PatientSymptom,
)
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.repositories import followups, results
from app.repositories.patients import assemble_patient
from app.repositories.versioning import history, replace_current
from tests.helpers import GAD, criteria_for, make_patient, preliminary_result, symptom_detail, synthesis_for


@pytest.fixture
def session(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture
def patient(session, session_factory) -> Patient:
    return session.get(Patient, make_patient(session_factory))


# ------------------------------------------------------------------ versioning


def test_replace_current_keeps_history(session, patient) -> None:
    key = {"patient_id": patient.id, "name": "Guilt"}
    first = replace_current(session, PatientSymptom, key, {"position": 0})
    second = replace_current(session, PatientSymptom, key, {"position": 0}, created_by="followup")
    session.commit()

    assert (first.version, second.version) == (1, 2)
    versions = history(session, PatientSymptom, **key)
    assert [v.version for v in versions] == [1, 2]
    assert [v.is_current for v in versions] == [False, True]
    assert [v.created_by for v in versions] == ["initial", "followup"]


def test_only_one_current_row_per_key(session, patient) -> None:
    session.add_all(
        [
            PatientSymptom(patient_id=patient.id, name="Guilt", position=0, version=1, is_current=True),
            PatientSymptom(patient_id=patient.id, name="Guilt", position=0, version=2, is_current=True),
        ]
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_different_keys_can_each_be_current(session, patient) -> None:
    replace_current(session, PatientSymptom, {"patient_id": patient.id, "name": "A"}, {"position": 0})
    replace_current(session, PatientSymptom, {"patient_id": patient.id, "name": "B"}, {"position": 1})
    session.commit()
    assert results.get_symptoms(session, patient) is None  # extraction not marked done yet
    patient.symptoms_extracted_at = patient.created_at
    assert results.get_symptoms(session, patient) == ["A", "B"]


def test_deleting_a_patient_removes_its_results(session, patient) -> None:
    results.save_symptoms(session, patient, ["Guilt"])
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    session.commit()

    session.delete(patient)
    session.commit()
    assert session.scalars(select(PatientSymptom)).all() == []
    assert session.scalars(select(CandidateDiagnosis)).all() == []
    assert session.scalars(select(CriterionAssessmentRecord)).all() == []


# ---------------------------------------------------------------- stage results


def test_symptoms_and_details_roundtrip(session, patient) -> None:
    assert results.get_symptoms(session, patient) is None
    results.save_symptoms(session, patient, ["Guilt", "Insomnia"])
    assert results.get_symptoms(session, patient) == ["Guilt", "Insomnia"]
    assert results.get_symptom_details(session, patient) is None  # not analyzed yet

    details = [symptom_detail("Guilt"), symptom_detail("Insomnia", "ambiguous")]
    results.save_symptom_details(session, patient, details)
    assert results.get_symptom_details(session, patient) == details


def test_preliminary_roundtrip_keeps_order(session, patient) -> None:
    stored = preliminary_result(Adjustment_Disorder=0.9, Schizophrenia=0.4, Specific_Phobia=0.4)
    results.save_preliminary(session, patient, stored)
    assert results.get_preliminary(session, patient) == stored


def test_criteria_only_returned_when_complete(session, patient) -> None:
    partial = criteria_for(GAD)
    first = next(iter(partial["criteria"]))
    results.save_criteria(session, patient, {GAD: {"criteria": {first: partial["criteria"][first]}}})
    assert results.get_criteria(session, patient) == {}  # unfinished diagnosis is not "done"

    # Saving the full set fills in the rest without duplicating what is stored.
    results.save_criteria(session, patient, {GAD: partial})
    assert results.get_criteria(session, patient) == {GAD: partial}
    rows = session.scalars(select(CriterionAssessmentRecord)).all()
    assert len(rows) == len(DSM_DIAGNOSTIC_FRAMEWORK[GAD]["criteria"])
    assert all(row.version == 1 for row in rows)


def test_synthesis_records_the_criteria_it_was_built_from(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    results.save_synthesis(session, patient, {GAD: synthesis_for(GAD)})
    assert results.get_synthesis(session, patient) == {GAD: synthesis_for(GAD)}

    record = session.scalar(select(DiagnosisSynthesisRecord))
    criterion_ids = {row.id for row in session.scalars(select(CriterionAssessmentRecord))}
    assert set(record.criterion_assessment_ids) == criterion_ids

    # Saving again does not create a second version.
    results.save_synthesis(session, patient, {GAD: synthesis_for(GAD, "different")})
    assert len(session.scalars(select(DiagnosisSynthesisRecord)).all()) == 1


def test_a_new_criterion_version_keeps_the_old_one(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD, "partially_supported")})
    candidate = session.scalar(select(CandidateDiagnosis))
    replace_current(
        session,
        CriterionAssessmentRecord,
        {"candidate_id": candidate.id, "criterion_id": "A"},
        {
            "criterion_name": "Excessive anxiety and worry",
            "assessment": "supported",
            "clinical_assessment": "After the follow-up answer.",
            "answer_ids": [1],
        },
        created_by="followup",
    )
    versions = history(session, CriterionAssessmentRecord, candidate_id=candidate.id, criterion_id="A")
    assert [(v.version, v.assessment, v.is_current) for v in versions] == [
        (1, "partially_supported", False),
        (2, "supported", True),
    ]
    assert results.get_criteria(session, patient)  # the current one is what is returned
    current = results.get_criteria(session, patient)[GAD]["criteria"]["A"]
    assert current["assessment"] == "supported"


# --------------------------------------------------------------------- follow-ups

SOURCE_A = {"stage": "criteria_assessment", "diagnosis": GAD, "criterion_id": "A"}
SOURCE_B = {"stage": "symptom_details", "symptom": "Guilt"}


def answer(session, patient, question: str, source: dict, text: str = "An answer.") -> list[dict]:
    return followups.save_answers(session, patient, [{"question": question, "source": source, "text": text}])


def test_a_question_is_stored_when_it_is_first_answered(session, patient) -> None:
    assert followups.get_followups(session, patient) == []
    saved = answer(session, patient, "Q1", SOURCE_A, "Six months.")
    assert saved == [{"question": "Q1", "source": SOURCE_A, "answer": "Six months."}]
    assert len(session.scalars(select(FollowUpQuestionRecord)).all()) == 1


def test_empty_answers_store_nothing(session, patient) -> None:
    assert answer(session, patient, "Q1", SOURCE_A, "   ") == []
    assert session.scalars(select(FollowUpQuestionRecord)).all() == []


def test_answered_questions_keep_the_order_they_were_first_answered(session, patient) -> None:
    answer(session, patient, "Q1", SOURCE_A)
    answer(session, patient, "Q2", SOURCE_B)
    answer(session, patient, "Q1", SOURCE_A, "Changed.")  # does not move it
    assert [item["question"] for item in followups.get_followups(session, patient)] == ["Q1", "Q2"]


def test_questions_link_to_the_candidate_diagnosis(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    answer(session, patient, "Q1", SOURCE_A)
    row = session.scalar(select(FollowUpQuestionRecord))
    candidate = session.scalar(select(CandidateDiagnosis))
    assert (row.candidate_id, row.diagnosis, row.criterion_id) == (candidate.id, GAD, "A")


def test_same_question_from_two_places_is_two_rows(session, patient) -> None:
    other = {**SOURCE_A, "criterion_id": "B"}
    answer(session, patient, "Q", SOURCE_A)
    answer(session, patient, "Q", other)
    assert len(session.scalars(select(FollowUpQuestionRecord)).all()) == 2


def test_nothing_needs_recomputing_until_an_answer_is_given(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    assert followups.candidates_to_recompute(session, patient) == []


# -------------------------------------------------------------------- API shape

PATIENT_KEYS = {
    "id",
    "presenting_notes",
    "status",
    "symptoms",
    "symptom_details",
    "preliminary_diagnosis",
    "criterion_assessments",
    "diagnostic_synthesis",
    "comparative_diagnosis",
    "followup_questions",
    "created_at",
}


def test_assembled_patient_has_the_same_keys_as_before(session, patient) -> None:
    assert set(assemble_patient(session, patient)) == PATIENT_KEYS


def test_assemble_empty_results_are_none_until_the_run_finishes(session, patient) -> None:
    results.save_symptoms(session, patient, ["Guilt"])
    results.save_symptom_details(session, patient, [symptom_detail("Guilt")])
    results.save_preliminary(session, patient, preliminary_result(Specific_Phobia=0.1))

    running = assemble_patient(session, patient)
    assert running["criterion_assessments"] is None and running["diagnostic_synthesis"] is None

    patient.status = "processed"  # nothing reached the threshold: an empty result, not a missing one
    finished = assemble_patient(session, patient)
    assert finished["criterion_assessments"] == {} and finished["diagnostic_synthesis"] == {}


def test_assemble_full_patient_validates_against_the_api_model(session, patient) -> None:
    from app.schemas.patient import PatientRead

    results.save_symptoms(session, patient, ["Guilt"])
    results.save_symptom_details(session, patient, [symptom_detail("Guilt")])
    results.save_preliminary(session, patient, preliminary_result(Generalized_Anxiety_Disorder=0.9))
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    results.save_synthesis(session, patient, {GAD: synthesis_for(GAD)})
    answer(session, patient, "Q", SOURCE_A)
    patient.status = "processed"

    read = PatientRead.model_validate(assemble_patient(session, patient))
    assert read.symptoms == ["Guilt"]
    assert read.preliminary_diagnosis.preliminary_diagnosis == GAD
    assert GAD in read.criterion_assessments and GAD in read.diagnostic_synthesis
    assert read.followup_questions[0].question == "Q"


# ----------------------------------------------------------------------- answers


def test_answers_are_kept_as_history_and_the_diagnosis_needs_recomputing(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    candidate = session.scalar(select(CandidateDiagnosis))
    assert followups.candidates_to_recompute(session, patient) == []

    saved = followups.save_answers(
        session, patient, [{"question": "How long?", "source": SOURCE_A, "text": "  About six months. "}]
    )
    assert saved == [{"question": "How long?", "source": SOURCE_A, "answer": "About six months."}]
    assert followups.candidates_to_recompute(session, patient) == [candidate]

    # The same text again, and an empty one, change nothing.
    followups.save_answers(session, patient, [{"question": "How long?", "source": SOURCE_A, "text": "About six months."}])
    followups.save_answers(session, patient, [{"question": "How long?", "source": SOURCE_A, "text": "   "}])
    assert len(session.scalars(select(FollowUpAnswer)).all()) == 1

    # A changed answer is a new row; the old one stays; the latest is returned.
    saved = followups.save_answers(
        session, patient, [{"question": "How long?", "source": SOURCE_A, "text": "Closer to a year."}]
    )
    assert saved[0]["answer"] == "Closer to a year."
    assert [a.text for a in session.scalars(select(FollowUpAnswer).order_by(FollowUpAnswer.id))] == [
        "About six months.",
        "Closer to a year.",
    ]


def test_symptom_answers_are_stored_but_nothing_is_recomputed(session, patient) -> None:
    results.save_criteria(session, patient, {GAD: criteria_for(GAD)})
    followups.save_answers(session, patient, [{"question": "Q", "source": SOURCE_B, "text": "Answer"}])
    assert len(session.scalars(select(FollowUpAnswer)).all()) == 1
    assert followups.candidates_to_recompute(session, patient) == []

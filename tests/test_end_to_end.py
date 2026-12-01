"""The whole task, using the real pipeline code with a fake OpenAI client."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import CandidateDiagnosis, ComparativeDiagnosisRecord, CriterionAssessmentRecord, Patient
from app.pipeline import artifacts
from app.pipeline import comparative as comparative_module
from app.pipeline import criteria as criteria_module
from app.pipeline import preliminary_diagnosis as prelim_module
from app.pipeline import symptom_details as details_module
from app.pipeline import symptoms as symptoms_module
from app.pipeline import synthesis as synthesis_module
from app.pipeline.comparative import ComparativeDiagnosis
from app.pipeline.criteria import CriterionAssessment
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.pipeline.symptom_details import SymptomDetails
from app.pipeline.symptoms import SymptomExtraction
from app.repositories import followups, results
from app.repositories.patients import assemble_patient
from app.repositories.versioning import history
from app.worker import tasks
from tests.helpers import GAD, make_patient
from tests.test_synthesis import llm_output

NARRATIVE = "I feel guilty all the time. I worry about everything."


class FakeOpenAI:
    """Answers every kind of call the pipeline makes, and remembers what it was sent."""

    def __init__(self) -> None:
        self.criterion_status = "partially_supported"
        self.sent: list[dict] = []
        self.responses = SimpleNamespace(parse=self._parse)
        self.decisions = SimpleNamespace(create=self._decide)

    def _parse(self, *, model, instructions, input, text_format):
        self.sent.append({"kind": text_format.__name__, "instructions": instructions, "input": input})
        if text_format is SymptomExtraction:
            parsed = SymptomExtraction(symptoms=["Guilt", "Worry"])
        elif text_format is SymptomDetails:
            name = input.split("Symptom to investigate:\n")[1].split("\n")[0]
            parsed = SymptomDetails(
                symptom=name, assessment="supported", description="x", temporal_characteristics=None,
                severity=None, context=None, functional_impairment=None,
                evidence=["I feel guilty"], missing_information=["When did it start?"],
            )
        elif text_format is CriterionAssessment:
            parsed = CriterionAssessment(
                clinical_assessment="x", temporal_assessment=None, evidence=["I feel guilty"],
                missing_information=["How long?"], assessment=self.criterion_status,
            )
        elif text_format is ComparativeDiagnosis:
            candidates = json.loads(input)["diagnostic_candidates"]
            parsed = ComparativeDiagnosis(
                comparative_assessment="Compared.", alternative_candidates=[], potential_comorbidities=[],
                missing_information=["Family history?"], leading_candidate=next(iter(candidates)),
            )
        else:
            parsed = llm_output()
        return SimpleNamespace(
            output_parsed=parsed,
            model_dump=lambda mode="python": {"id": "resp_1", "output_parsed": parsed.model_dump()},
        )

    def _decide(self, *, model, input, questions):
        self.sent.append({"kind": "decisions", "input": input})
        answers = [
            SimpleNamespace(name=q["name"], type="predicate", probability=0.9 if GAD in q["instructions"] else 0.1)
            for q in questions
        ]
        return SimpleNamespace(answers=answers)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeOpenAI:
    client = FakeOpenAI()
    for module in (symptoms_module, details_module, prelim_module, criteria_module, synthesis_module, comparative_module):
        monkeypatch.setattr(module, "get_client", lambda client=client: client)
    monkeypatch.setattr(artifacts, "root", lambda: tmp_path / "artifacts")
    monkeypatch.setattr(details_module, "RETRY_DELAY_SECONDS", 0, raising=False)
    return client


def tree(base: Path) -> list[str]:
    return sorted(str(path.relative_to(base)) for path in base.rglob("*.json"))


def test_a_full_run_saves_every_call_and_the_results(fake, session_factory, tmp_path) -> None:
    patient_id = make_patient(session_factory, NARRATIVE)
    assert tasks.process_patient.apply(args=[patient_id]).successful()

    criteria_ids = list(DSM_DIAGNOSTIC_FRAMEWORK[GAD]["criteria"])
    gad = "generalized_anxiety_disorder"
    assert tree(tmp_path / "artifacts" / str(patient_id)) == sorted(
        [
            "01_symptoms.json",
            "02_symptom_details/guilt.json",
            "02_symptom_details/worry.json",
            "03_preliminary_diagnosis.json",
            *[f"04_criteria/{gad}/{cid.lower()}.json" for cid in criteria_ids],
            f"05_synthesis/{gad}.json",
            "06_comparative_diagnosis.json",
        ]
    )

    with session_factory() as session:
        body = assemble_patient(session, session.get(Patient, patient_id))
    assert body["status"] == "processed"
    assert body["symptoms"] == ["Guilt", "Worry"]
    assert list(body["criterion_assessments"]) == [GAD] and list(body["diagnostic_synthesis"]) == [GAD]
    assert body["comparative_diagnosis"]["leading_candidate"] == GAD


def test_a_follow_up_answer_changes_the_next_run(fake, session_factory, tmp_path) -> None:
    patient_id = make_patient(session_factory, NARRATIVE)
    tasks.process_patient.apply(args=[patient_id])

    source = {"stage": "criteria_assessment", "diagnosis": GAD, "criterion_id": "A"}
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        followups.save_answers(
            session, patient, [{"question": "How long?", "source": source, "text": "Over six months."}]
        )
        session.commit()

    fake.criterion_status = "supported"  # the answer changes the assessment
    sent_before = len(fake.sent)
    assert tasks.process_patient.apply(args=[patient_id]).successful()

    new_calls = fake.sent[sent_before:]
    # Criterion A, then the synthesis (both with the doctor's notes), then the comparison.
    assert [call["kind"] for call in new_calls] == [
        "CriterionAssessment", "DiagnosticSynthesis", "ComparativeDiagnosis",
    ]
    for call in new_calls[:2]:
        assert json.loads(call["input"])["doctors_notes"] == [{"question": "How long?", "answer": "Over six months."}]
        assert "Doctor's notes" in call["instructions"]

    # What was sent is saved next to the first run, not over it.
    base = tmp_path / "artifacts" / str(patient_id)
    assert (base / "04_criteria" / "generalized_anxiety_disorder" / "a.v2.json").exists()
    assert (base / "05_synthesis" / "generalized_anxiety_disorder.v2.json").exists()
    assert not (base / "04_criteria" / "generalized_anxiety_disorder" / "b.v2.json").exists()
    saved = json.loads((base / "04_criteria" / "generalized_anxiety_disorder" / "a.v2.json").read_text())
    assert json.loads(saved["request"]["input"])["doctors_notes"][0]["answer"] == "Over six months."

    with session_factory() as session:
        candidate = session.scalar(select(CandidateDiagnosis))
        versions = history(session, CriterionAssessmentRecord, candidate_id=candidate.id, criterion_id="A")
        assert [(v.version, v.assessment) for v in versions] == [(1, "partially_supported"), (2, "supported")]
        assert followups.candidates_to_recompute(session, session.get(Patient, patient_id)) == []
        body = assemble_patient(session, session.get(Patient, patient_id))
        assert body["criterion_assessments"][GAD]["criteria"]["A"]["assessment"] == "supported"
        assert body["followup_questions"][0]["answer"] == "Over six months."

    with session_factory() as session:
        versions = history(session, ComparativeDiagnosisRecord, patient_id=patient_id)
        assert [(v.version, v.is_current) for v in versions] == [(1, False), (2, True)]
        assert versions[0].synthesis_ids != versions[1].synthesis_ids

    # Running again with nothing new makes no more calls.
    count = len(fake.sent)
    tasks.process_patient.apply(args=[patient_id])
    assert len(fake.sent) == count

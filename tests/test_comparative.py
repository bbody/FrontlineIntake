import json
from types import SimpleNamespace

import pytest

from app.pipeline import comparative as c
from app.repositories import results
from app.repositories.versioning import history
from app.models import ComparativeDiagnosisRecord, Patient
from tests.helpers import ADJ, GAD, make_patient, synthesis_for


def output(leading: str | None = GAD) -> c.ComparativeDiagnosis:
    return c.ComparativeDiagnosis(
        comparative_assessment="Compared.",
        alternative_candidates=[c.AlternativeCandidate(diagnosis=ADJ, comparative_assessment="Less likely.")],
        potential_comorbidities=[],
        missing_information=["Family history?"],
        leading_candidate=leading,
    )


def fake_client(monkeypatch: pytest.MonkeyPatch, parsed) -> list[dict]:
    sent: list[dict] = []

    def parse(**request):
        sent.append(request)
        return SimpleNamespace(output_parsed=parsed, model_dump=lambda mode="python": {})

    monkeypatch.setattr(c, "get_client", lambda: SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    return sent


SYNTHESES = {GAD: synthesis_for(GAD, "Anxiety summary."), ADJ: synthesis_for(ADJ, "Adjustment summary.")}


def test_only_the_assessment_and_summary_of_each_candidate_are_sent(monkeypatch) -> None:
    sent = fake_client(monkeypatch, output())
    result = c.synthesize_comparative_diagnosis("Narrative.", SYNTHESES)

    payload = json.loads(sent[0]["input"])
    assert payload["patient_narrative"] == "Narrative."
    assert payload["diagnostic_candidates"][GAD] == {"assessment": "partially_supported", "clinical_summary": "Anxiety summary."}
    assert result["leading_candidate"] == GAD


def test_no_leading_candidate_is_allowed(monkeypatch) -> None:
    fake_client(monkeypatch, output(leading=None))
    assert c.synthesize_comparative_diagnosis("n", SYNTHESES)["leading_candidate"] is None


def test_an_unknown_leading_candidate_is_rejected(monkeypatch) -> None:
    fake_client(monkeypatch, output(leading="Something Else"))
    with pytest.raises(ValueError, match="Unknown leading candidate"):
        c.synthesize_comparative_diagnosis("n", SYNTHESES)


def test_a_missing_response_is_an_error(monkeypatch) -> None:
    fake_client(monkeypatch, None)
    with pytest.raises(ValueError):
        c.synthesize_comparative_diagnosis("n", SYNTHESES)


def test_saving_again_makes_a_new_version(session_factory) -> None:
    patient_id = make_patient(session_factory)
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        assert results.get_comparative(session, patient) is None
        results.save_comparative(session, patient, output().model_dump(), [1])
        results.save_comparative(session, patient, output(leading=None).model_dump(), [2], "followup")
        session.commit()

        versions = history(session, ComparativeDiagnosisRecord, patient_id=patient_id)
        assert [(v.version, v.is_current, v.created_by) for v in versions] == [
            (1, False, "initial"),
            (2, True, "followup"),
        ]
        assert results.get_comparative(session, patient)["leading_candidate"] is None
        assert results.get_comparative_synthesis_ids(session, patient) == [2]

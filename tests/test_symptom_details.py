from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.pipeline import evidence, symptom_details as sd
from app.pipeline.evidence import RetryableError, index_evidence
from app.models import Patient
from app.repositories import results
from tests.helpers import make_patient, run_task

NARRATIVE = "I feel guilty about “the mistake” at work. I can't sleep."


def details(**overrides) -> sd.SymptomDetails:
    data = dict(
        symptom="Guilt",
        assessment="supported",
        description="Reports guilt.",
        temporal_characteristics=None,
        severity=None,
        context="Work",
        functional_impairment=None,
        evidence=["I feel guilty"],
        missing_information=[],
    )
    data.update(overrides)
    return sd.SymptomDetails(**data)


def fake_client(parsed) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=parsed)
    return client


def test_index_evidence_exact_and_normalised() -> None:
    evidence, indexes = index_evidence(NARRATIVE, ['I feel guilty', '"the mistake"'])
    assert evidence == ["I feel guilty", "“the mistake”"]
    assert [(i.start, i.end) for i in indexes] == [
        (0, 13),
        (NARRATIVE.index("“"), NARRATIVE.index("”") + 1),
    ]


def test_index_evidence_rejects_invented_quote() -> None:
    with pytest.raises(RetryableError):
        index_evidence(NARRATIVE, ["I never sleep"])


def test_extract_symptom_details_indexes_evidence() -> None:
    with patch.object(sd, "get_client", return_value=fake_client(details())):
        result = sd.extract_symptom_details(NARRATIVE, "Guilt")
    assert result.evidence_index[0].start == 0
    assert result.evidence_index[0].end == len("I feel guilty")


@pytest.mark.parametrize(
    "overrides",
    [
        {"symptom": "Renamed"},
        {"assessment": "missing"},  # missing but has evidence
        {"evidence": []},  # supported but no evidence
    ],
)
def test_extract_symptom_details_validation(overrides) -> None:
    with patch.object(sd, "get_client", return_value=fake_client(details(**overrides))):
        with pytest.raises(ValueError):
            sd.extract_symptom_details(NARRATIVE, "Guilt")


def test_analyze_symptoms_retries_bad_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(evidence, "RETRY_DELAY_SECONDS", 0)
    client = MagicMock()
    client.responses.parse.side_effect = [
        SimpleNamespace(output_parsed=details(evidence=["invented"])),
        SimpleNamespace(output_parsed=details()),
    ]
    with patch.object(sd, "get_client", return_value=client):
        results = sd.analyze_symptoms(NARRATIVE, ["Guilt"])
    assert len(results) == 1
    assert results[0]["evidence"] == ["I feel guilty"]
    assert client.responses.parse.call_count == 2


def test_task_stores_details_and_skips_when_present(session_factory) -> None:
    patient_id = make_patient(session_factory)
    first = run_task(session_factory, patient_id)
    first["analyze_symptoms"].assert_called_once()
    second = run_task(session_factory, patient_id)
    second["analyze_symptoms"].assert_not_called()
    with session_factory() as session:
        patient = session.get(Patient, patient_id)
        details = results.get_symptom_details(session, patient)
        assert details[0]["symptom"] == "Guilt"
        assert details[0]["evidence_index"] == [{"start": 0, "end": 5}]
        assert details[0]["missing_information"] == ["when did it start?"]

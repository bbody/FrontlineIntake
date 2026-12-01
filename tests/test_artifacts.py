import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.pipeline import artifacts
from app.pipeline import criteria as criteria_module
from app.pipeline import preliminary_diagnosis as prelim_module
from app.pipeline import symptom_details as details_module
from app.pipeline import symptoms as symptoms_module
from app.pipeline import synthesis as synthesis_module
from app.pipeline.criteria import CriterionAssessment, assess_criteria
from app.pipeline.symptom_details import SymptomDetails
from app.pipeline.symptoms import SymptomExtraction
from tests.helpers import ADJ, GAD, criteria_for
from tests.test_synthesis import llm_output

NARRATIVE = "I feel guilty all the time."


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(artifacts, "root", lambda: tmp_path / "artifacts")
    return tmp_path / "artifacts" / "7"


def files(folder: Path) -> list[str]:
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*.json"))


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class FakeResponse:
    """Looks like an OpenAI SDK response: it can describe itself as JSON and has the parsed result."""

    def __init__(self, parsed) -> None:
        self.output_parsed = parsed

    def model_dump(self, mode: str = "python") -> dict:
        return {"id": "resp_123", "usage": {"total_tokens": 42}, "output_parsed": self.output_parsed.model_dump()}


def client_returning(parsed) -> MagicMock:
    client = MagicMock()
    client.responses.parse.return_value = FakeResponse(parsed)
    return client


# ---------------------------------------------------------------- the file itself


def test_a_call_saves_the_full_request_and_response(folder: Path) -> None:
    client = client_returning(SymptomExtraction(symptoms=["Guilt"]))
    with artifacts.for_patient(7), patch.object(symptoms_module, "get_client", return_value=client):
        symptoms_module.extract_symptoms(NARRATIVE)

    assert files(folder) == ["01_symptoms.json"]
    saved = read(folder / "01_symptoms.json")
    # What was sent: the model, the instructions, the exact input and the output format.
    assert saved["request"]["model"]
    assert saved["request"]["instructions"] == symptoms_module.symptom_extraction_instructions
    assert saved["request"]["input"] == NARRATIVE
    assert saved["request"]["text_format"]["name"] == "SymptomExtraction"
    assert "symptoms" in saved["request"]["text_format"]["json_schema"]["properties"]
    # What came back: the whole response, not just the parsed part.
    assert saved["response"]["id"] == "resp_123"
    assert saved["response"]["output_parsed"] == {"symptoms": ["Guilt"]}
    assert "error" not in saved


def test_a_failed_call_still_saves_what_was_sent(folder: Path) -> None:
    client = MagicMock()
    client.responses.parse.side_effect = RuntimeError("rate limited")
    with artifacts.for_patient(7), patch.object(symptoms_module, "get_client", return_value=client):
        with pytest.raises(RuntimeError):
            symptoms_module.extract_symptoms(NARRATIVE)

    saved = read(folder / "01_symptoms.json")
    assert saved["request"]["input"] == NARRATIVE
    assert saved["error"] == "RuntimeError: rate limited"
    assert "response" not in saved


def test_the_response_is_saved_even_if_validation_rejects_it(folder: Path) -> None:
    bad = SymptomDetails(
        symptom="Renamed",  # the code rejects a model that renames the symptom
        assessment="supported",
        description="x",
        temporal_characteristics=None,
        severity=None,
        context=None,
        functional_impairment=None,
        evidence=["I feel guilty"],
        missing_information=[],
    )
    with artifacts.for_patient(7), patch.object(details_module, "get_client", return_value=client_returning(bad)):
        with pytest.raises(ValueError):
            details_module.extract_symptom_details(NARRATIVE, "Guilt")
    assert read(folder / "02_symptom_details" / "guilt.json")["response"]["output_parsed"]["symptom"] == "Renamed"


def test_calling_a_step_again_never_overwrites(folder: Path) -> None:
    client = client_returning(SymptomExtraction(symptoms=["Guilt"]))
    with artifacts.for_patient(7), patch.object(symptoms_module, "get_client", return_value=client):
        for _ in range(3):
            symptoms_module.extract_symptoms(NARRATIVE)
    assert files(folder) == ["01_symptoms.json", "01_symptoms.v2.json", "01_symptoms.v3.json"]


def test_nothing_is_written_without_a_patient_or_when_turned_off(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(artifacts, "root", lambda: tmp_path / "artifacts")
    client = client_returning(SymptomExtraction(symptoms=[]))
    with patch.object(symptoms_module, "get_client", return_value=client):
        symptoms_module.extract_symptoms(NARRATIVE)  # no patient set
    monkeypatch.setattr(artifacts, "root", lambda: None)
    with artifacts.for_patient(7), patch.object(symptoms_module, "get_client", return_value=client):
        symptoms_module.extract_symptoms(NARRATIVE)  # turned off
    assert not (tmp_path / "artifacts").exists()


def test_names_cannot_escape_the_patient_folder(folder: Path) -> None:
    with artifacts.for_patient(7):
        with artifacts.record_call(["02_symptom_details", "../../etc/passwd"], {"input": "x"}) as call:
            call.response = {"ok": True}
    assert files(folder) == ["02_symptom_details/etc_passwd.json"]


def test_a_failure_to_write_does_not_break_the_pipeline(tmp_path, monkeypatch) -> None:
    blocked = tmp_path / "artifacts"
    blocked.write_text("a file where the folder should go")
    monkeypatch.setattr(artifacts, "root", lambda: blocked)
    client = client_returning(SymptomExtraction(symptoms=["Guilt"]))
    with artifacts.for_patient(7), patch.object(symptoms_module, "get_client", return_value=client):
        assert symptoms_module.extract_symptoms(NARRATIVE) == ["Guilt"]


# ------------------------------------------------------------------- the layout


def test_each_stage_has_its_own_file_or_folder(folder: Path) -> None:
    assessment = CriterionAssessment(
        clinical_assessment="x", temporal_assessment=None, evidence=[], missing_information=[], assessment="supported"
    )
    with artifacts.for_patient(7):
        with patch.object(details_module, "get_client", return_value=client_returning(
            SymptomDetails(symptom="Guilt", assessment="supported", description="x", temporal_characteristics=None,
                           severity=None, context=None, functional_impairment=None, evidence=["I feel guilty"],
                           missing_information=[])
        )):
            details_module.extract_symptom_details(NARRATIVE, "Guilt")
        with patch.object(criteria_module, "get_client", return_value=client_returning(assessment)):
            criteria_module.assess_single_criterion(NARRATIVE, GAD, "A")
        with patch.object(synthesis_module, "get_client", return_value=client_returning(llm_output())):
            synthesis_module.synthesize_single_diagnosis(NARRATIVE, GAD, criteria_for(GAD)["criteria"])
        decisions = MagicMock()
        decisions.decisions.create.return_value = SimpleNamespace(
            answers=[SimpleNamespace(name="diagnosis_0", type="predicate", probability=0.9)]
        )
        with patch.object(prelim_module, "get_client", return_value=decisions):
            prelim_module.assess_preliminary_diagnoses(NARRATIVE, [], ["Adjustment Disorder"])

    assert files(folder) == [
        "02_symptom_details/guilt.json",
        "03_preliminary_diagnosis.json",
        "04_criteria/generalized_anxiety_disorder/a.json",
        "05_synthesis/generalized_anxiety_disorder.json",
    ]
    prelim = read(folder / "03_preliminary_diagnosis.json")
    assert prelim["request"]["questions"][0]["name"] == "diagnosis_0"
    assert prelim["response"]["answers"][0]["probability"] == 0.9


def test_criteria_are_two_levels_deep_even_when_run_in_parallel(folder: Path) -> None:
    assessment = CriterionAssessment(
        clinical_assessment="x", temporal_assessment=None, evidence=[], missing_information=[], assessment="supported"
    )
    preliminary = {
        "diagnosis_probabilities": [
            {"diagnosis": GAD, "probability": 0.9, "status": "predicate"},
            {"diagnosis": ADJ, "probability": 0.8, "status": "predicate"},
        ]
    }
    with artifacts.for_patient(7), patch.object(criteria_module, "get_client", return_value=client_returning(assessment)):
        assess_criteria(NARRATIVE, preliminary)  # one thread per diagnosis

    from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK as F

    expected = sorted(
        [f"04_criteria/{name.lower().replace(' ', '_')}/{cid.lower()}.json" for name in (GAD, ADJ) for cid in F[name]["criteria"]]
    )
    assert files(folder) == expected


def test_the_doctors_notes_show_up_in_what_was_sent(folder: Path) -> None:
    assessment = CriterionAssessment(
        clinical_assessment="x", temporal_assessment=None, evidence=[], missing_information=[], assessment="supported"
    )
    notes = [{"question": "How long?", "answer": "Six months."}]
    with artifacts.for_patient(7), patch.object(criteria_module, "get_client", return_value=client_returning(assessment)):
        criteria_module.assess_single_criterion(NARRATIVE, GAD, "A")
        criteria_module.assess_single_criterion(NARRATIVE, GAD, "A", notes)

    base = folder / "04_criteria" / "generalized_anxiety_disorder"
    assert sorted(path.name for path in base.iterdir()) == ["a.json", "a.v2.json"]
    first = json.loads(read(base / "a.json")["request"]["input"])
    second = json.loads(read(base / "a.v2.json")["request"]["input"])
    assert "doctors_notes" not in first
    assert second["doctors_notes"] == notes
    assert "Doctor's notes" in read(base / "a.v2.json")["request"]["instructions"]

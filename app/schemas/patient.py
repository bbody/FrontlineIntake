from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer

from app.pipeline.comparative import ComparativeDiagnosis
from app.pipeline.criteria import DiagnosisCriteria
from app.pipeline.preliminary_diagnosis import PreliminaryDiagnosis
from app.pipeline.synthesis import DiagnosisSynthesis
from app.pipeline.symptom_details import SymptomDetailsIndexed


class FollowUpSource(BaseModel):
    """Where a follow-up question came from, so it can be traced back to its stage and diagnosis."""

    stage: Literal["symptom_details", "criteria_assessment", "diagnostic_synthesis"]
    diagnosis: str | None = None
    symptom: str | None = None
    criterion_id: str | None = None
    finding_type: (
        Literal["temporal_relationships", "criterion_relationships", "qualification_assessments"] | None
    ) = None
    criterion_ids: list[str] | None = None
    rule_id: str | None = None

    @model_serializer(mode="wrap")
    def _omit_unset_fields(self, handler):
        # Only send the fields that apply to this kind of source.
        return {key: value for key, value in handler(self).items() if value is not None}


class FollowUpQuestion(BaseModel):
    question: str = Field(min_length=1)
    source: FollowUpSource
    # The doctor's latest answer, if there is one. Ignored when setting the list of questions.
    answer: str | None = None

    @model_serializer(mode="wrap")
    def _omit_missing_answer(self, handler):
        data = handler(self)
        if data.get("answer") is None:
            data.pop("answer", None)
        return data


class FollowUpAnswerIn(BaseModel):
    """An answer to one follow-up question, identified by the question and where it came from."""

    question: str = Field(min_length=1)
    source: FollowUpSource
    text: str


class PatientCreate(BaseModel):
    presenting_notes: str = Field(min_length=1)


class PatientCreated(BaseModel):
    id: int


class PatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    presenting_notes: str
    status: str
    symptoms: list[str] | None
    symptom_details: list[SymptomDetailsIndexed] | None
    preliminary_diagnosis: PreliminaryDiagnosis | None
    criterion_assessments: dict[str, DiagnosisCriteria] | None
    diagnostic_synthesis: dict[str, DiagnosisSynthesis] | None
    comparative_diagnosis: ComparativeDiagnosis | None = None
    followup_questions: list[FollowUpQuestion] = []
    created_at: datetime

    @field_validator("followup_questions", mode="before")
    @classmethod
    def _no_questions_yet(cls, value):
        return [] if value is None else value

from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Versioned, utcnow


class DiagnosisScore(Versioned, Base):
    """Preliminary diagnosis: the probability for one possible diagnosis."""

    __tablename__ = "diagnosis_scores"
    __table_args__ = (
        UniqueConstraint("patient_id", "diagnosis", "version", name="uq_diagnosis_scores_version"),
        Index(
            "uq_diagnosis_scores_current",
            "patient_id",
            "diagnosis",
            unique=True,
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    diagnosis: Mapped[str] = mapped_column(String(255))
    probability: Mapped[float | None] = mapped_column(Float, default=None)
    status: Mapped[str] = mapped_column(String(32))
    # Rank in the result (highest probability first), so the original order can be rebuilt.
    position: Mapped[int]


class CandidateDiagnosis(Base):
    """A diagnosis that is being worked up for a patient (above the threshold, with criteria).

    Stable across versions: its criterion assessments and syntheses are versioned underneath it.
    It needs recomputing whenever it has follow-up answers that no re-evaluation has used yet.
    """

    __tablename__ = "candidate_diagnoses"
    __table_args__ = (UniqueConstraint("patient_id", "diagnosis", name="uq_candidate_diagnoses"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    diagnosis: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CriterionAssessmentRecord(Versioned, Base):
    """Assessment of one diagnostic criterion for a candidate diagnosis."""

    __tablename__ = "criterion_assessments"
    __table_args__ = (
        UniqueConstraint("candidate_id", "criterion_id", "version", name="uq_criterion_assessments_version"),
        Index(
            "uq_criterion_assessments_current",
            "candidate_id",
            "criterion_id",
            unique=True,
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidate_diagnoses.id", ondelete="CASCADE"), index=True
    )
    criterion_id: Mapped[str] = mapped_column(String(64))
    criterion_name: Mapped[str] = mapped_column(String(255))
    assessment: Mapped[str] = mapped_column(String(32))
    clinical_assessment: Mapped[str] = mapped_column(Text)
    temporal_assessment: Mapped[str | None] = mapped_column(Text, default=None)
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    evidence_index: Mapped[list] = mapped_column(JSON, default=list)
    missing_information: Mapped[list] = mapped_column(JSON, default=list)
    # Follow-up answers that were used as input for this version.
    answer_ids: Mapped[list] = mapped_column(JSON, default=list)


class ComparativeDiagnosisRecord(Versioned, Base):
    """The comparison of all of a patient's diagnosis syntheses, with the leading candidate."""

    __tablename__ = "comparative_diagnoses"
    __table_args__ = (
        UniqueConstraint("patient_id", "version", name="uq_comparative_diagnoses_version"),
        Index(
            "uq_comparative_diagnoses_current",
            "patient_id",
            unique=True,
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    comparative_assessment: Mapped[str] = mapped_column(Text)
    leading_candidate: Mapped[str | None] = mapped_column(String(255), default=None)
    alternative_candidates: Mapped[list] = mapped_column(JSON, default=list)
    potential_comorbidities: Mapped[list] = mapped_column(JSON, default=list)
    missing_information: Mapped[list] = mapped_column(JSON, default=list)
    # The synthesis rows this comparison was built from.
    synthesis_ids: Mapped[list] = mapped_column(JSON, default=list)


class DiagnosisSynthesisRecord(Versioned, Base):
    """Rule results, findings and summary for a candidate diagnosis."""

    __tablename__ = "diagnosis_syntheses"
    __table_args__ = (
        UniqueConstraint("candidate_id", "version", name="uq_diagnosis_syntheses_version"),
        Index(
            "uq_diagnosis_syntheses_current",
            "candidate_id",
            unique=True,
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidate_diagnoses.id", ondelete="CASCADE"), index=True
    )
    assessment: Mapped[str] = mapped_column(String(32))
    clinical_summary: Mapped[str] = mapped_column(Text)
    rule_results: Mapped[dict] = mapped_column(JSON, default=dict)
    temporal_relationships: Mapped[list] = mapped_column(JSON, default=list)
    criterion_relationships: Mapped[list] = mapped_column(JSON, default=list)
    qualification_assessments: Mapped[list] = mapped_column(JSON, default=list)
    # The criterion assessment rows this synthesis was built from.
    criterion_assessment_ids: Mapped[list] = mapped_column(JSON, default=list)

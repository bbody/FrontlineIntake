from sqlalchemy import JSON, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Versioned


class PatientSymptom(Versioned, Base):
    """A symptom extracted from the notes, plus its analysis (filled in by the next stage)."""

    __tablename__ = "patient_symptoms"
    __table_args__ = (
        UniqueConstraint("patient_id", "name", "version", name="uq_patient_symptoms_version"),
        Index(
            "uq_patient_symptoms_current",
            "patient_id",
            "name",
            unique=True,
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    name: Mapped[str] = mapped_column(String(255))

    # Analysis; null until the symptom has been analyzed.
    assessment: Mapped[str | None] = mapped_column(String(32), default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    temporal_characteristics: Mapped[str | None] = mapped_column(Text, default=None)
    severity: Mapped[str | None] = mapped_column(Text, default=None)
    context: Mapped[str | None] = mapped_column(Text, default=None)
    functional_impairment: Mapped[str | None] = mapped_column(Text, default=None)
    evidence: Mapped[list | None] = mapped_column(JSON, default=None)
    evidence_index: Mapped[list | None] = mapped_column(JSON, default=None)
    missing_information: Mapped[list | None] = mapped_column(JSON, default=None)

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import utcnow


class FollowUpQuestionRecord(Base):
    """A follow-up question that has been answered, with where it came from.

    Which questions are ticked is kept by the frontend; a question is stored when it is first answered.
    """

    __tablename__ = "followup_questions"
    __table_args__ = (UniqueConstraint("patient_id", "source_key", name="uq_followup_questions_source"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)

    # Where it came from, as columns so questions can be looked up by criterion or diagnosis.
    stage: Mapped[str] = mapped_column(String(32))
    diagnosis: Mapped[str | None] = mapped_column(String(255), default=None)
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidate_diagnoses.id", ondelete="SET NULL"), default=None, index=True
    )
    symptom: Mapped[str | None] = mapped_column(String(255), default=None)
    criterion_id: Mapped[str | None] = mapped_column(String(64), default=None)
    finding_type: Mapped[str | None] = mapped_column(String(48), default=None)
    criterion_ids: Mapped[list | None] = mapped_column(JSON, default=None)
    rule_id: Mapped[str | None] = mapped_column(String(64), default=None)

    # Hash of the question and its source: the same question from the same place is one row.
    source_key: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FollowUpAnswer(Base):
    """The doctor's answer to a question. Append-only: the latest row is the current answer."""

    __tablename__ = "followup_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("followup_questions.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Set when a re-evaluation has used this answer.
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

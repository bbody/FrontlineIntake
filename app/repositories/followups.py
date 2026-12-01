import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CandidateDiagnosis, FollowUpAnswer, FollowUpQuestionRecord, Patient

SOURCE_FIELDS = ("stage", "diagnosis", "symptom", "criterion_id", "finding_type", "criterion_ids", "rule_id")


def source_key(question: str, source: dict) -> str:
    """The same question from the same place always gives the same key."""
    canonical = {key: value for key, value in source.items() if value is not None}
    return hashlib.sha1(json.dumps([question, canonical], sort_keys=True).encode()).hexdigest()


def latest_answer(session: Session, question: FollowUpQuestionRecord) -> FollowUpAnswer | None:
    return session.scalar(
        select(FollowUpAnswer)
        .where(FollowUpAnswer.question_id == question.id)
        .order_by(FollowUpAnswer.id.desc())
        .limit(1)
    )


def get_followups(session: Session, patient: Patient) -> list[dict]:
    """The questions that have been answered, each with its latest answer.

    Which questions are ticked is kept by the frontend; only answered questions are stored here.
    """
    rows = session.scalars(
        select(FollowUpQuestionRecord)
        .where(FollowUpQuestionRecord.patient_id == patient.id)
        .order_by(FollowUpQuestionRecord.id)
    )
    items = []
    for row in rows:
        answer = latest_answer(session, row)
        if answer is None:
            continue
        items.append(
            {
                "question": row.question,
                "source": {
                    field: getattr(row, field) for field in SOURCE_FIELDS if getattr(row, field) is not None
                },
                "answer": answer.text,
            }
        )
    return items


def save_answers(session: Session, patient: Patient, answers: list[dict]) -> list[dict]:
    """Record the doctor's answers.

    A question is stored the first time it is answered. Each answer is a new row, so earlier
    answers are kept as history. An unchanged or empty answer is skipped. A new answer stays
    "unapplied" until a re-evaluation uses it. Answers to questions that came from the symptom
    analysis are stored but nothing is recomputed for them yet.
    """
    questions = {
        row.source_key: row
        for row in session.scalars(
            select(FollowUpQuestionRecord).where(FollowUpQuestionRecord.patient_id == patient.id)
        )
    }
    candidates = {
        candidate.diagnosis: candidate.id
        for candidate in session.scalars(
            select(CandidateDiagnosis).where(CandidateDiagnosis.patient_id == patient.id)
        )
    }
    now = datetime.now(UTC)

    for item in answers:
        text = item["text"].strip()
        if not text:
            continue

        key = source_key(item["question"], item["source"])
        question = questions.get(key)
        if question is None:
            source = item["source"]
            question = FollowUpQuestionRecord(
                patient_id=patient.id,
                question=item["question"],
                source_key=key,
                candidate_id=candidates.get(source.get("diagnosis")),
                **{field: source.get(field) for field in SOURCE_FIELDS},
            )
            session.add(question)
            session.flush()
            questions[key] = question

        previous = latest_answer(session, question)
        if previous is not None and previous.text == text:
            continue
        session.add(FollowUpAnswer(question_id=question.id, text=text, created_at=now))

    session.flush()
    return get_followups(session, patient)


@dataclass
class AnsweredQuestion:
    question: FollowUpQuestionRecord
    answer: FollowUpAnswer  # the latest answer


def answered_questions(session: Session, candidate_id: int) -> list[AnsweredQuestion]:
    """The questions about a diagnosis that have an answer, with their latest answer."""
    rows = session.scalars(
        select(FollowUpQuestionRecord)
        .where(
            FollowUpQuestionRecord.candidate_id == candidate_id,
        )
        .order_by(FollowUpQuestionRecord.id)
    )
    answered = []
    for row in rows:
        answer = latest_answer(session, row)
        if answer is not None:
            answered.append(AnsweredQuestion(row, answer))
    return answered


def unapplied_answers(session: Session, candidate_id: int) -> list[FollowUpAnswer]:
    """Answers about a diagnosis that no re-evaluation has used yet."""
    return list(
        session.scalars(
            select(FollowUpAnswer)
            .join(FollowUpQuestionRecord, FollowUpAnswer.question_id == FollowUpQuestionRecord.id)
            .where(
                FollowUpQuestionRecord.candidate_id == candidate_id,
                FollowUpAnswer.applied_at.is_(None),
            )
            .order_by(FollowUpAnswer.id)
        )
    )


def mark_applied(session: Session, answers: list[FollowUpAnswer]) -> None:
    now = datetime.now(UTC)
    for answer in answers:
        answer.applied_at = now
    session.flush()


def candidates_to_recompute(session: Session, patient: Patient) -> list[CandidateDiagnosis]:
    """Diagnoses that have follow-up answers no re-evaluation has used yet."""
    candidates = session.scalars(
        select(CandidateDiagnosis).where(CandidateDiagnosis.patient_id == patient.id).order_by(CandidateDiagnosis.id)
    )
    return [candidate for candidate in candidates if unapplied_answers(session, candidate.id)]

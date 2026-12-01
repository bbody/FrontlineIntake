"""Recompute diagnoses that have new follow-up answers.

For each such diagnosis, the criteria the answers relate to are assessed again with the
doctor's notes added to the model input. Each new assessment becomes a new version. If any
criterion's status changed, the diagnosis synthesis (rules and findings) is run again too, also
with the doctor's notes. Diagnoses are re-evaluated in parallel, one thread each.
"""

import logging
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.models import CandidateDiagnosis, FollowUpAnswer, FollowUpQuestionRecord, Patient
from app.pipeline.criteria import assess_single_criterion
from app.pipeline.evidence import retry_on_invalid_evidence
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.pipeline.parallel import run_per_diagnosis
from app.pipeline.synthesis import synthesize_single_diagnosis
from app.repositories import followups, results

logger = logging.getLogger(__name__)


@dataclass
class Plan:
    """Everything one diagnosis needs, gathered up front so threads never touch the database."""

    candidate: CandidateDiagnosis
    old_criteria: dict[str, dict]
    # Criteria to assess again, with the doctor's notes that relate to each: [{"question", "answer"}].
    criterion_notes: dict[str, list[dict]]
    criterion_answer_ids: dict[str, list[int]]
    # All of the doctor's notes about the diagnosis, for the synthesis.
    diagnosis_notes: list[dict]
    # Some answers relate to no single criterion (e.g. a rule); the synthesis is run again for them.
    resynthesize: bool
    unapplied: list[FollowUpAnswer] = field(default_factory=list)


def _notes(answered: list[followups.AnsweredQuestion]) -> list[dict]:
    return [{"question": item.question.question, "answer": item.answer.text} for item in answered]


def _related_criteria(question: FollowUpQuestionRecord) -> set[str]:
    if question.criterion_id:
        return {question.criterion_id}
    return set(question.criterion_ids or [])


def _make_plan(session: Session, candidate: CandidateDiagnosis) -> Plan | None:
    old_criteria = results.get_candidate_criteria(session, candidate)
    if old_criteria is None:
        return None  # not fully assessed yet, so there is nothing to compare against

    answered = followups.answered_questions(session, candidate.id)
    unapplied = followups.unapplied_answers(session, candidate.id)
    questions = {item.question.id: item.question for item in answered}

    affected: set[str] = set()
    resynthesize = False
    for answer in unapplied:
        question = questions.get(answer.question_id) or session.get(FollowUpQuestionRecord, answer.question_id)
        related = _related_criteria(question) & set(old_criteria)
        if related:
            affected |= related
        else:
            resynthesize = True

    criterion_notes: dict[str, list[dict]] = {}
    criterion_answer_ids: dict[str, list[int]] = {}
    for criterion_id in affected:
        related = [item for item in answered if criterion_id in _related_criteria(item.question)]
        criterion_notes[criterion_id] = _notes(related)
        criterion_answer_ids[criterion_id] = [item.answer.id for item in related]

    return Plan(
        candidate=candidate,
        old_criteria=old_criteria,
        criterion_notes=criterion_notes,
        criterion_answer_ids=criterion_answer_ids,
        diagnosis_notes=_notes(answered),
        resynthesize=resynthesize,
        unapplied=unapplied,
    )


def _evaluate(narrative: str, plan: Plan) -> dict:
    """Run the model calls for one diagnosis (in its own thread)."""
    diagnosis = plan.candidate.diagnosis
    framework = DSM_DIAGNOSTIC_FRAMEWORK[diagnosis]

    new_criteria: dict[str, dict] = {}
    for criterion_id, notes in plan.criterion_notes.items():
        assessment = retry_on_invalid_evidence(
            assess_single_criterion, narrative, diagnosis, criterion_id, notes
        )
        new_criteria[criterion_id] = {
            "criterion_name": framework["criteria"][criterion_id]["name"],
            **assessment.model_dump(),
        }

    status_changed = any(
        criterion["assessment"] != plan.old_criteria[criterion_id]["assessment"]
        for criterion_id, criterion in new_criteria.items()
    )

    synthesis = None
    if status_changed or plan.resynthesize:
        merged = {**plan.old_criteria, **new_criteria}
        synthesis = retry_on_invalid_evidence(
            synthesize_single_diagnosis, narrative, diagnosis, merged, plan.diagnosis_notes
        )

    return {"criteria": new_criteria, "synthesis": synthesis, "status_changed": status_changed}


def reevaluate(session: Session, patient: Patient) -> None:
    """Recompute every diagnosis of the patient that has unused follow-up answers. Does nothing if none."""
    plans: dict[str, Plan] = {}
    for candidate in followups.candidates_to_recompute(session, patient):
        plan = _make_plan(session, candidate)
        if plan is not None:
            plans[candidate.diagnosis] = plan

    logger.info("Patient %s: %d diagnoses to recompute", patient.id, len(plans))
    if not plans:
        return

    applied: set[str] = set()

    def apply(done: dict) -> None:
        for diagnosis, result in done.items():
            if diagnosis in applied:
                continue
            plan = plans[diagnosis]
            results.save_criterion_versions(
                session, plan.candidate, result["criteria"], plan.criterion_answer_ids, "followup"
            )
            if result["synthesis"] is not None:
                results.save_synthesis_version(session, plan.candidate, result["synthesis"], "followup")
            followups.mark_applied(session, plan.unapplied)
            session.commit()
            applied.add(diagnosis)
            logger.info(
                "Patient %s: re-evaluated one diagnosis (%d criteria, status changed: %s, synthesis rerun: %s)",
                patient.id,
                len(result["criteria"]),
                result["status_changed"],
                result["synthesis"] is not None,
            )

    run_per_diagnosis(
        pending=list(plans),
        existing=None,
        work=lambda diagnosis: _evaluate(patient.presenting_notes, plans[diagnosis]),
        on_done=apply,
        label="Re-evaluation",
    )

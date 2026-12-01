import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Patient
from app.repositories import followups
from app.repositories.patients import assemble_patient
from app.schemas.patient import (
    FollowUpAnswerIn,
    FollowUpQuestion,
    PatientCreate,
    PatientCreated,
    PatientRead,
)
from app.worker.tasks import process_patient

logger = logging.getLogger(__name__)

# The pipeline is running, so a retry would start a second run. (A patient that is only
# "pending" may be stuck, for example if the worker was down, so it can still be retried.)
RUNNING_STATUSES = {"processing", "recomputing"}

router = APIRouter()


@router.post("", response_model=PatientCreated, status_code=status.HTTP_201_CREATED)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)) -> Patient:
    patient = Patient(presenting_notes=payload.presenting_notes)
    db.add(patient)
    db.commit()
    logger.info("Patient %s created (%d chars of notes)", patient.id, len(payload.presenting_notes))
    # Enqueue only after the commit so the worker can never see a missing row.
    result = process_patient.delay(patient.id)
    logger.info("Enqueued process_patient for patient %s (task %s)", patient.id, result.id)
    return patient


@router.get("/{patient_id}", response_model=PatientRead)
def get_patient(patient_id: int, db: Session = Depends(get_db)) -> dict:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
    return assemble_patient(db, patient)


@router.post(
    "/{patient_id}/retry",
    response_model=PatientRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_patient(patient_id: int, db: Session = Depends(get_db)) -> dict:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
    if patient.status in RUNNING_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Patient is already being processed")

    # Keep completed stages: the task skips any stage that already has results,
    # so a retry only pays for the stages that are still missing.
    patient.status = "pending"
    db.commit()
    logger.info("Patient %s queued for retry", patient.id)

    result = process_patient.delay(patient.id)
    logger.info("Enqueued process_patient for patient %s (task %s)", patient.id, result.id)
    return assemble_patient(db, patient)


@router.post("/{patient_id}/followup-answers", response_model=list[FollowUpQuestion])
def submit_followup_answers(
    patient_id: int, answers: list[FollowUpAnswerIn], db: Session = Depends(get_db)
) -> list[dict]:
    """Save the doctor's answers. Diagnoses they relate to are recomputed with the new information.

    Only allowed once the patient has been processed: while the pipeline is running, or after it
    failed, the results the answers refer to are not settled.
    """
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
    if patient.status != "processed":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Answers can only be submitted once the patient has been processed (status: {patient.status})",
        )

    saved = followups.save_answers(
        db, patient, [{**answer.model_dump(exclude_none=True)} for answer in answers]
    )

    recompute = bool(followups.candidates_to_recompute(db, patient))
    if recompute:
        patient.status = "recomputing"
    db.commit()
    logger.info("Patient %s: follow-up answers submitted (recompute: %s)", patient.id, recompute)

    if recompute:
        # Enqueue only after the commit so the worker sees the answers.
        result = process_patient.delay(patient.id)
        logger.info("Enqueued process_patient for patient %s (task %s)", patient.id, result.id)
    return saved

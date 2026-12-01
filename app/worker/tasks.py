import logging

import openai

from app.db.session import SessionLocal
from app.models import Patient
from app.pipeline import artifacts
from app.pipeline.criteria import assess_criteria
from app.pipeline.preliminary_diagnosis import assess_preliminary_diagnoses
from app.pipeline.symptom_details import analyze_symptoms
from app.pipeline.synthesis import synthesize_diagnoses
from app.pipeline.symptoms import extract_symptoms
from app.repositories import results
from app.services.comparative import ensure_comparative
from app.services.reevaluation import reevaluate
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)


def _set_status(patient_id: int, status: str) -> None:
    with SessionLocal() as session:
        patient = session.get(Patient, patient_id)
        if patient is not None:
            patient.status = status
            session.commit()
    logger.info("Patient %s status -> %s", patient_id, status)


@celery_app.task(bind=True, max_retries=3)
def process_patient(self, patient_id: int) -> None:
    logger.info(
        "Starting process_patient for patient %s (attempt %d)",
        patient_id,
        self.request.retries + 1,
    )
    try:
        # Requests to and responses from OpenAI are saved under this patient's artifacts folder.
        with artifacts.for_patient(patient_id), SessionLocal() as session:
            patient = session.get(Patient, patient_id)
            if patient is None:
                logger.warning("Patient %s not found, nothing to do", patient_id)
                return

            notes = patient.presenting_notes

            # Skip stages that already completed so retries don't repeat paid calls.
            symptoms = results.get_symptoms(session, patient)
            if symptoms is None:
                symptoms = extract_symptoms(notes)
                results.save_symptoms(session, patient, symptoms)
                session.commit()
            else:
                logger.info("Patient %s: symptoms already extracted, skipping", patient_id)

            details = results.get_symptom_details(session, patient)
            if details is None:
                details = analyze_symptoms(notes, symptoms)
                results.save_symptom_details(session, patient, details)
                session.commit()
            else:
                logger.info("Patient %s: symptom details already analyzed, skipping", patient_id)

            preliminary = results.get_preliminary(session, patient)
            if preliminary is None:
                preliminary = assess_preliminary_diagnoses(notes, details)
                results.save_preliminary(session, patient, preliminary)
                session.commit()
            else:
                logger.info("Patient %s: preliminary diagnosis already done, skipping", patient_id)

            # Each diagnosis is saved as it finishes, so a retry only assesses the
            # diagnoses that are still missing.
            def save_progress(done: dict) -> None:
                results.save_criteria(session, patient, done)
                session.commit()

            criteria = assess_criteria(
                notes,
                preliminary,
                existing=results.get_criteria(session, patient),
                on_diagnosis_done=save_progress,
            )
            results.save_criteria(session, patient, criteria)
            session.commit()

            def save_synthesis(done: dict) -> None:
                results.save_synthesis(session, patient, done)
                session.commit()

            synthesis = synthesize_diagnoses(
                notes,
                criteria,
                existing=results.get_synthesis(session, patient),
                on_diagnosis_done=save_synthesis,
            )
            results.save_synthesis(session, patient, synthesis)
            session.commit()

            # Diagnoses with new follow-up answers are recomputed, with those answers added.
            reevaluate(session, patient)

            # Compare the diagnoses, unless that comparison is already up to date.
            ensure_comparative(session, patient)

            patient.status = "processed"
            session.commit()
        logger.info("Finished process_patient for patient %s", patient_id)
    except openai.APIError as exc:
        if self.request.retries >= self.max_retries:
            logger.error("Patient %s: OpenAI error, out of retries: %s", patient_id, exc)
            _set_status(patient_id, "failed")
            raise
        countdown = 2**self.request.retries
        logger.warning(
            "Patient %s: OpenAI error (%s), retrying in %ds (retry %d/%d)",
            patient_id, type(exc).__name__, countdown, self.request.retries + 1, self.max_retries,
        )
        raise self.retry(exc=exc, countdown=countdown)
    except Exception:
        logger.exception("Patient %s: processing failed", patient_id)
        _set_status(patient_id, "failed")
        raise

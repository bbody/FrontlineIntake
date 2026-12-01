"""Keep the comparative diagnosis in step with the diagnosis syntheses it is built from."""

import logging

from sqlalchemy.orm import Session

from app.models import Patient
from app.pipeline.comparative import synthesize_comparative_diagnosis
from app.repositories import results

logger = logging.getLogger(__name__)


def ensure_comparative(session: Session, patient: Patient) -> None:
    """Run the comparative diagnosis if it is missing or built from older syntheses.

    A new synthesis version (for example after the doctor's answers) gives a new row id, so the
    stored comparison no longer matches and a new version is written. Otherwise nothing is called.
    """
    synthesis_ids = results.current_synthesis_ids(session, patient)
    if not synthesis_ids:
        return  # no diagnosis was worked up, so there is nothing to compare

    stored_ids = results.get_comparative_synthesis_ids(session, patient)
    if stored_ids == synthesis_ids:
        logger.info("Patient %s: comparative diagnosis is up to date, skipping", patient.id)
        return

    result = synthesize_comparative_diagnosis(patient.presenting_notes, results.get_synthesis(session, patient))
    results.save_comparative(
        session, patient, result, synthesis_ids, "initial" if stored_ids is None else "followup"
    )
    session.commit()
    logger.info("Patient %s: comparative diagnosis saved (leading: %s)", patient.id, result["leading_candidate"])

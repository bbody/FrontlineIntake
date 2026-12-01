from sqlalchemy.orm import Session

from app.models import Patient
from app.repositories import followups, results


def assemble_patient(session: Session, patient: Patient) -> dict:
    """The patient and all of its current results, in the shape the API returns."""
    symptoms = results.get_symptoms(session, patient)
    details = results.get_symptom_details(session, patient)
    preliminary = results.get_preliminary(session, patient)
    criteria = results.get_criteria(session, patient)
    synthesis = results.get_synthesis(session, patient)
    comparative = results.get_comparative(session, patient)

    # A finished run with nothing to assess is an empty result, not a missing one.
    finished = patient.status == "processed"
    if preliminary is None:
        criteria_out = synthesis_out = None
    else:
        criteria_out = criteria if criteria or finished else None
        synthesis_out = synthesis if synthesis or (finished and not criteria) else None

    return {
        "id": patient.id,
        "presenting_notes": patient.presenting_notes,
        "status": patient.status,
        "symptoms": symptoms,
        "symptom_details": details,
        "preliminary_diagnosis": preliminary,
        "criterion_assessments": criteria_out,
        "diagnostic_synthesis": synthesis_out,
        "comparative_diagnosis": comparative,
        "followup_questions": followups.get_followups(session, patient),
        "created_at": patient.created_at,
    }

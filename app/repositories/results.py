"""Reading and writing the pipeline results.

Every function uses the same dict shapes as the functions in `app.pipeline`, so the pipeline
code does not need to know how results are stored.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CandidateDiagnosis,
    ComparativeDiagnosisRecord,
    CriterionAssessmentRecord,
    DiagnosisScore,
    DiagnosisSynthesisRecord,
    Patient,
    PatientSymptom,
)
from app.pipeline.framework import DSM_DIAGNOSTIC_FRAMEWORK
from app.repositories.versioning import current_row, replace_current

# ---------------------------------------------------------------- symptoms


def _current_symptoms(session: Session, patient: Patient) -> list[PatientSymptom]:
    return list(
        session.scalars(
            select(PatientSymptom)
            .where(PatientSymptom.patient_id == patient.id, PatientSymptom.is_current)
            .order_by(PatientSymptom.position)
        )
    )


def get_symptoms(session: Session, patient: Patient) -> list[str] | None:
    """The extracted symptom names, or None if extraction has not run."""
    if patient.symptoms_extracted_at is None:
        return None
    return [symptom.name for symptom in _current_symptoms(session, patient)]


def save_symptoms(session: Session, patient: Patient, names: list[str], created_by: str = "initial") -> None:
    names = list(dict.fromkeys(names))  # drop duplicates, keep order

    # A symptom that is no longer reported stops being current but stays as history.
    for symptom in _current_symptoms(session, patient):
        if symptom.name not in names:
            symptom.is_current = False
    session.flush()

    for position, name in enumerate(names):
        replace_current(
            session,
            PatientSymptom,
            {"patient_id": patient.id, "name": name},
            {"position": position},
            created_by,
        )
    patient.symptoms_extracted_at = datetime.now(UTC)


def get_symptom_details(session: Session, patient: Patient) -> list[dict] | None:
    """Per-symptom analysis, or None until every symptom has been analyzed."""
    if patient.symptoms_extracted_at is None:
        return None
    symptoms = _current_symptoms(session, patient)
    if any(symptom.assessment is None for symptom in symptoms):
        return None
    return [
        {
            "symptom": symptom.name,
            "assessment": symptom.assessment,
            "description": symptom.description,
            "temporal_characteristics": symptom.temporal_characteristics,
            "severity": symptom.severity,
            "context": symptom.context,
            "functional_impairment": symptom.functional_impairment,
            "evidence": symptom.evidence or [],
            "missing_information": symptom.missing_information or [],
            "evidence_index": symptom.evidence_index or [],
        }
        for symptom in symptoms
    ]


def save_symptom_details(session: Session, patient: Patient, details: list[dict]) -> None:
    """Fill in the analysis of the current symptoms (completes their current version)."""
    by_name = {symptom.name: symptom for symptom in _current_symptoms(session, patient)}
    for item in details:
        symptom = by_name[item["symptom"]]
        symptom.assessment = item["assessment"]
        symptom.description = item["description"]
        symptom.temporal_characteristics = item["temporal_characteristics"]
        symptom.severity = item["severity"]
        symptom.context = item["context"]
        symptom.functional_impairment = item["functional_impairment"]
        symptom.evidence = item["evidence"]
        symptom.evidence_index = item["evidence_index"]
        symptom.missing_information = item["missing_information"]
    session.flush()


# ------------------------------------------------------ preliminary diagnosis


def get_preliminary(session: Session, patient: Patient) -> dict | None:
    rows = list(
        session.scalars(
            select(DiagnosisScore)
            .where(DiagnosisScore.patient_id == patient.id, DiagnosisScore.is_current)
            .order_by(DiagnosisScore.position)
        )
    )
    if not rows:
        return None

    top = rows[0]
    return {
        "preliminary_diagnosis": top.diagnosis if top.probability is not None else None,
        "preliminary_diagnosis_probability": top.probability,
        "diagnosis_probabilities": [
            {"diagnosis": row.diagnosis, "probability": row.probability, "status": row.status}
            for row in rows
        ],
    }


def save_preliminary(session: Session, patient: Patient, result: dict, created_by: str = "initial") -> None:
    for position, item in enumerate(result["diagnosis_probabilities"]):
        replace_current(
            session,
            DiagnosisScore,
            {"patient_id": patient.id, "diagnosis": item["diagnosis"]},
            {"probability": item["probability"], "status": item["status"], "position": position},
            created_by,
        )


# ------------------------------------------------------- candidates and criteria


def get_or_create_candidate(session: Session, patient_id: int, diagnosis: str) -> CandidateDiagnosis:
    candidate = session.scalar(
        select(CandidateDiagnosis).where(
            CandidateDiagnosis.patient_id == patient_id, CandidateDiagnosis.diagnosis == diagnosis
        )
    )
    if candidate is None:
        candidate = CandidateDiagnosis(patient_id=patient_id, diagnosis=diagnosis)
        session.add(candidate)
        session.flush()
    return candidate


def _candidates(session: Session, patient: Patient) -> list[CandidateDiagnosis]:
    return list(
        session.scalars(
            select(CandidateDiagnosis)
            .where(CandidateDiagnosis.patient_id == patient.id)
            .order_by(CandidateDiagnosis.id)
        )
    )


def _current_criteria(session: Session, candidate: CandidateDiagnosis) -> dict[str, CriterionAssessmentRecord]:
    rows = session.scalars(
        select(CriterionAssessmentRecord).where(
            CriterionAssessmentRecord.candidate_id == candidate.id, CriterionAssessmentRecord.is_current
        )
    )
    return {row.criterion_id: row for row in rows}


def get_candidate_criteria(session: Session, candidate: CandidateDiagnosis) -> dict[str, dict] | None:
    """The current criterion assessments of one diagnosis, or None if it is not fully assessed."""
    framework = DSM_DIAGNOSTIC_FRAMEWORK.get(candidate.diagnosis)
    rows = _current_criteria(session, candidate)
    if framework is None or not set(framework["criteria"]) <= set(rows):
        return None
    return {
        criterion_id: {
            "criterion_name": rows[criterion_id].criterion_name,
            "clinical_assessment": rows[criterion_id].clinical_assessment,
            "temporal_assessment": rows[criterion_id].temporal_assessment,
            "evidence": rows[criterion_id].evidence,
            "missing_information": rows[criterion_id].missing_information,
            "assessment": rows[criterion_id].assessment,
            "evidence_index": rows[criterion_id].evidence_index,
        }
        for criterion_id in framework["criteria"]
    }


def get_criteria(session: Session, patient: Patient) -> dict:
    """Criterion assessments for every diagnosis that has been fully assessed."""
    results = {}
    for candidate in _candidates(session, patient):
        criteria = get_candidate_criteria(session, candidate)
        if criteria is not None:  # an unfinished diagnosis will be assessed again
            results[candidate.diagnosis] = {"criteria": criteria}
    return results


def save_criterion_versions(
    session: Session,
    candidate: CandidateDiagnosis,
    criteria: dict[str, dict],
    answer_ids: dict[str, list[int]],
    created_by: str,
) -> None:
    """Write a new version of each given criterion; the older versions stay as history."""
    for criterion_id, criterion in criteria.items():
        replace_current(
            session,
            CriterionAssessmentRecord,
            {"candidate_id": candidate.id, "criterion_id": criterion_id},
            {
                "criterion_name": criterion["criterion_name"],
                "assessment": criterion["assessment"],
                "clinical_assessment": criterion["clinical_assessment"],
                "temporal_assessment": criterion["temporal_assessment"],
                "evidence": criterion["evidence"],
                "evidence_index": criterion["evidence_index"],
                "missing_information": criterion["missing_information"],
                "answer_ids": answer_ids.get(criterion_id, []),
            },
            created_by,
        )


def save_synthesis_version(
    session: Session, candidate: CandidateDiagnosis, data: dict, created_by: str
) -> None:
    """Write a new version of the synthesis, built from the current criterion assessments."""
    replace_current(
        session,
        DiagnosisSynthesisRecord,
        {"candidate_id": candidate.id},
        {
            "assessment": data["assessment"],
            "clinical_summary": data["clinical_summary"],
            "rule_results": data["rule_results"],
            "temporal_relationships": data["temporal_relationships"],
            "criterion_relationships": data["criterion_relationships"],
            "qualification_assessments": data["qualification_assessments"],
            "criterion_assessment_ids": [row.id for row in _current_criteria(session, candidate).values()],
        },
        created_by,
    )


def save_criteria(session: Session, patient: Patient, results: dict, created_by: str = "initial") -> None:
    """Save the criteria of each diagnosis in `results` that is not stored yet."""
    for diagnosis, data in results.items():
        candidate = get_or_create_candidate(session, patient.id, diagnosis)
        stored = _current_criteria(session, candidate)
        for criterion_id, criterion in data["criteria"].items():
            if criterion_id in stored:
                continue
            replace_current(
                session,
                CriterionAssessmentRecord,
                {"candidate_id": candidate.id, "criterion_id": criterion_id},
                {
                    "criterion_name": criterion["criterion_name"],
                    "assessment": criterion["assessment"],
                    "clinical_assessment": criterion["clinical_assessment"],
                    "temporal_assessment": criterion["temporal_assessment"],
                    "evidence": criterion["evidence"],
                    "evidence_index": criterion["evidence_index"],
                    "missing_information": criterion["missing_information"],
                },
                created_by,
            )


# ------------------------------------------------------------------ synthesis


def get_synthesis(session: Session, patient: Patient) -> dict:
    results = {}
    for candidate in _candidates(session, patient):
        row = current_row(session, DiagnosisSynthesisRecord, candidate_id=candidate.id)
        if row is None:
            continue
        results[candidate.diagnosis] = {
            "rule_results": row.rule_results,
            "temporal_relationships": row.temporal_relationships,
            "criterion_relationships": row.criterion_relationships,
            "qualification_assessments": row.qualification_assessments,
            "clinical_summary": row.clinical_summary,
            "assessment": row.assessment,
        }
    return results


def save_synthesis(session: Session, patient: Patient, results: dict, created_by: str = "initial") -> None:
    """Save the synthesis of each diagnosis in `results` that is not stored yet."""
    for diagnosis, data in results.items():
        candidate = get_or_create_candidate(session, patient.id, diagnosis)
        if current_row(session, DiagnosisSynthesisRecord, candidate_id=candidate.id) is not None:
            continue
        save_synthesis_version(session, candidate, data, created_by)


# ---------------------------------------------------- comparative diagnosis


def current_synthesis_ids(session: Session, patient: Patient) -> list[int]:
    """Ids of the current synthesis rows of the patient, in a stable order."""
    rows = session.scalars(
        select(DiagnosisSynthesisRecord.id)
        .join(CandidateDiagnosis, DiagnosisSynthesisRecord.candidate_id == CandidateDiagnosis.id)
        .where(CandidateDiagnosis.patient_id == patient.id, DiagnosisSynthesisRecord.is_current)
        .order_by(DiagnosisSynthesisRecord.id)
    )
    return list(rows)


def get_comparative(session: Session, patient: Patient) -> dict | None:
    row = current_row(session, ComparativeDiagnosisRecord, patient_id=patient.id)
    if row is None:
        return None
    return {
        "comparative_assessment": row.comparative_assessment,
        "alternative_candidates": row.alternative_candidates,
        "potential_comorbidities": row.potential_comorbidities,
        "missing_information": row.missing_information,
        "leading_candidate": row.leading_candidate,
    }


def get_comparative_synthesis_ids(session: Session, patient: Patient) -> list[int] | None:
    """The synthesis rows the current comparative diagnosis was built from."""
    row = current_row(session, ComparativeDiagnosisRecord, patient_id=patient.id)
    return None if row is None else list(row.synthesis_ids)


def save_comparative(
    session: Session, patient: Patient, result: dict, synthesis_ids: list[int], created_by: str = "initial"
) -> None:
    """Write a new version of the comparative diagnosis; the older versions stay as history."""
    replace_current(
        session,
        ComparativeDiagnosisRecord,
        {"patient_id": patient.id},
        {
            "comparative_assessment": result["comparative_assessment"],
            "leading_candidate": result["leading_candidate"],
            "alternative_candidates": result["alternative_candidates"],
            "potential_comorbidities": result["potential_comorbidities"],
            "missing_information": result["missing_information"],
            "synthesis_ids": synthesis_ids,
        },
        created_by,
    )

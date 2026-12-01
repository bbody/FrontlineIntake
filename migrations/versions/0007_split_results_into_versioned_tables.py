"""split results into versioned tables

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30 11:15:46.378906

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers, used by Alembic.
revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    The pipeline results move out of JSON columns on `patients` into their own versioned
    tables. Existing results are NOT copied (agreed: start fresh): patients keep their id and
    notes, and are set back to `pending` so Retry regenerates their results.
    """
    op.execute("UPDATE patients SET status = 'pending'")

    op.create_table('candidate_diagnoses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('patient_id', sa.Integer(), nullable=False),
    sa.Column('diagnosis', sa.String(length=255), nullable=False),
    sa.Column('stale_since', sa.DateTime(timezone=True), nullable=True),
    sa.Column('stale_reason', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('patient_id', 'diagnosis', name='uq_candidate_diagnoses')
    )
    with op.batch_alter_table('candidate_diagnoses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_candidate_diagnoses_patient_id'), ['patient_id'], unique=False)

    op.create_table('diagnosis_scores',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('patient_id', sa.Integer(), nullable=False),
    sa.Column('diagnosis', sa.String(length=255), nullable=False),
    sa.Column('probability', sa.Float(), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('patient_id', 'diagnosis', 'version', name='uq_diagnosis_scores_version')
    )
    with op.batch_alter_table('diagnosis_scores', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_diagnosis_scores_patient_id'), ['patient_id'], unique=False)
        batch_op.create_index('uq_diagnosis_scores_current', ['patient_id', 'diagnosis'], unique=True, sqlite_where=sa.text('is_current'))

    op.create_table('patient_symptoms',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('patient_id', sa.Integer(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('assessment', sa.String(length=32), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('temporal_characteristics', sa.Text(), nullable=True),
    sa.Column('severity', sa.Text(), nullable=True),
    sa.Column('context', sa.Text(), nullable=True),
    sa.Column('functional_impairment', sa.Text(), nullable=True),
    sa.Column('evidence', sa.JSON(), nullable=True),
    sa.Column('evidence_index', sa.JSON(), nullable=True),
    sa.Column('missing_information', sa.JSON(), nullable=True),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('patient_id', 'name', 'version', name='uq_patient_symptoms_version')
    )
    with op.batch_alter_table('patient_symptoms', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_patient_symptoms_patient_id'), ['patient_id'], unique=False)
        batch_op.create_index('uq_patient_symptoms_current', ['patient_id', 'name'], unique=True, sqlite_where=sa.text('is_current'))

    op.create_table('criterion_assessments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('candidate_id', sa.Integer(), nullable=False),
    sa.Column('criterion_id', sa.String(length=64), nullable=False),
    sa.Column('criterion_name', sa.String(length=255), nullable=False),
    sa.Column('assessment', sa.String(length=32), nullable=False),
    sa.Column('clinical_assessment', sa.Text(), nullable=False),
    sa.Column('temporal_assessment', sa.Text(), nullable=True),
    sa.Column('evidence', sa.JSON(), nullable=False),
    sa.Column('evidence_index', sa.JSON(), nullable=False),
    sa.Column('missing_information', sa.JSON(), nullable=False),
    sa.Column('answer_ids', sa.JSON(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['candidate_id'], ['candidate_diagnoses.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('candidate_id', 'criterion_id', 'version', name='uq_criterion_assessments_version')
    )
    with op.batch_alter_table('criterion_assessments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_criterion_assessments_candidate_id'), ['candidate_id'], unique=False)
        batch_op.create_index('uq_criterion_assessments_current', ['candidate_id', 'criterion_id'], unique=True, sqlite_where=sa.text('is_current'))

    op.create_table('diagnosis_syntheses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('candidate_id', sa.Integer(), nullable=False),
    sa.Column('assessment', sa.String(length=32), nullable=False),
    sa.Column('clinical_summary', sa.Text(), nullable=False),
    sa.Column('rule_results', sa.JSON(), nullable=False),
    sa.Column('temporal_relationships', sa.JSON(), nullable=False),
    sa.Column('criterion_relationships', sa.JSON(), nullable=False),
    sa.Column('qualification_assessments', sa.JSON(), nullable=False),
    sa.Column('criterion_assessment_ids', sa.JSON(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['candidate_id'], ['candidate_diagnoses.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('candidate_id', 'version', name='uq_diagnosis_syntheses_version')
    )
    with op.batch_alter_table('diagnosis_syntheses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_diagnosis_syntheses_candidate_id'), ['candidate_id'], unique=False)
        batch_op.create_index('uq_diagnosis_syntheses_current', ['candidate_id'], unique=True, sqlite_where=sa.text('is_current'))

    op.create_table('followup_questions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('patient_id', sa.Integer(), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('stage', sa.String(length=32), nullable=False),
    sa.Column('diagnosis', sa.String(length=255), nullable=True),
    sa.Column('candidate_id', sa.Integer(), nullable=True),
    sa.Column('symptom', sa.String(length=255), nullable=True),
    sa.Column('criterion_id', sa.String(length=64), nullable=True),
    sa.Column('finding_type', sa.String(length=48), nullable=True),
    sa.Column('criterion_ids', sa.JSON(), nullable=True),
    sa.Column('rule_id', sa.String(length=64), nullable=True),
    sa.Column('source_key', sa.String(length=40), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['candidate_id'], ['candidate_diagnoses.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('patient_id', 'source_key', name='uq_followup_questions_source')
    )
    with op.batch_alter_table('followup_questions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_followup_questions_candidate_id'), ['candidate_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_followup_questions_patient_id'), ['patient_id'], unique=False)

    op.create_table('followup_answers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('applied_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['question_id'], ['followup_questions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('followup_answers', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_followup_answers_question_id'), ['question_id'], unique=False)

    with op.batch_alter_table('patients', schema=None) as batch_op:
        batch_op.add_column(sa.Column('symptoms_extracted_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.drop_column('symptoms')
        batch_op.drop_column('criterion_assessments')
        batch_op.drop_column('preliminary_diagnosis')
        batch_op.drop_column('diagnostic_synthesis')
        batch_op.drop_column('followup_questions')
        batch_op.drop_column('symptom_details')



def downgrade() -> None:
    """Downgrade schema. The structure comes back, but not the results (they were not copied)."""
    with op.batch_alter_table('patients', schema=None) as batch_op:
        batch_op.add_column(sa.Column('symptom_details', sqlite.JSON(), nullable=True))
        batch_op.add_column(sa.Column('followup_questions', sqlite.JSON(), nullable=True))
        batch_op.add_column(sa.Column('diagnostic_synthesis', sqlite.JSON(), nullable=True))
        batch_op.add_column(sa.Column('preliminary_diagnosis', sqlite.JSON(), nullable=True))
        batch_op.add_column(sa.Column('criterion_assessments', sqlite.JSON(), nullable=True))
        batch_op.add_column(sa.Column('symptoms', sqlite.JSON(), nullable=True))
        batch_op.drop_column('symptoms_extracted_at')

    with op.batch_alter_table('followup_answers', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_followup_answers_question_id'))

    op.drop_table('followup_answers')
    with op.batch_alter_table('followup_questions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_followup_questions_patient_id'))
        batch_op.drop_index(batch_op.f('ix_followup_questions_candidate_id'))

    op.drop_table('followup_questions')
    with op.batch_alter_table('diagnosis_syntheses', schema=None) as batch_op:
        batch_op.drop_index('uq_diagnosis_syntheses_current', sqlite_where=sa.text('is_current'))
        batch_op.drop_index(batch_op.f('ix_diagnosis_syntheses_candidate_id'))

    op.drop_table('diagnosis_syntheses')
    with op.batch_alter_table('criterion_assessments', schema=None) as batch_op:
        batch_op.drop_index('uq_criterion_assessments_current', sqlite_where=sa.text('is_current'))
        batch_op.drop_index(batch_op.f('ix_criterion_assessments_candidate_id'))

    op.drop_table('criterion_assessments')
    with op.batch_alter_table('patient_symptoms', schema=None) as batch_op:
        batch_op.drop_index('uq_patient_symptoms_current', sqlite_where=sa.text('is_current'))
        batch_op.drop_index(batch_op.f('ix_patient_symptoms_patient_id'))

    op.drop_table('patient_symptoms')
    with op.batch_alter_table('diagnosis_scores', schema=None) as batch_op:
        batch_op.drop_index('uq_diagnosis_scores_current', sqlite_where=sa.text('is_current'))
        batch_op.drop_index(batch_op.f('ix_diagnosis_scores_patient_id'))

    op.drop_table('diagnosis_scores')
    with op.batch_alter_table('candidate_diagnoses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_candidate_diagnoses_patient_id'))

    op.drop_table('candidate_diagnoses')

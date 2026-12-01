"""add comparative diagnoses

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-30 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. Existing patients get a comparative diagnosis on their next run."""
    op.create_table('comparative_diagnoses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('patient_id', sa.Integer(), nullable=False),
    sa.Column('comparative_assessment', sa.Text(), nullable=False),
    sa.Column('leading_candidate', sa.String(length=255), nullable=True),
    sa.Column('alternative_candidates', sa.JSON(), nullable=False),
    sa.Column('potential_comorbidities', sa.JSON(), nullable=False),
    sa.Column('missing_information', sa.JSON(), nullable=False),
    sa.Column('synthesis_ids', sa.JSON(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('patient_id', 'version', name='uq_comparative_diagnoses_version')
    )
    with op.batch_alter_table('comparative_diagnoses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_comparative_diagnoses_patient_id'), ['patient_id'], unique=False)
        batch_op.create_index(
            'uq_comparative_diagnoses_current',
            ['patient_id'],
            unique=True,
            sqlite_where=sa.text('is_current'),
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('comparative_diagnoses', schema=None) as batch_op:
        batch_op.drop_index('uq_comparative_diagnoses_current', sqlite_where=sa.text('is_current'))
        batch_op.drop_index(batch_op.f('ix_comparative_diagnoses_patient_id'))

    op.drop_table('comparative_diagnoses')

"""followup questions are stored when answered

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-30 12:26:20.960427

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    Which questions are ticked now lives in the browser, so the table only needs the questions
    that were answered. Questions that were only ticked (never answered) are deleted.
    """
    op.execute("DELETE FROM followup_questions WHERE id NOT IN (SELECT question_id FROM followup_answers)")

    with op.batch_alter_table('followup_questions', schema=None) as batch_op:
        batch_op.drop_column('position')
        batch_op.drop_column('removed_at')


def downgrade() -> None:
    """Downgrade schema. Deleted unanswered questions are not restored."""
    with op.batch_alter_table('followup_questions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('removed_at', sa.DATETIME(), nullable=True))
        batch_op.add_column(sa.Column('position', sa.INTEGER(), nullable=False, server_default='0'))


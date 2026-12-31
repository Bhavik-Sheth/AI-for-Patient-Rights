"""store a case file on a case; mark whether a passage is in force

Revision ID: 0004_case_files
Revises: 0003_sources
Create Date: 2026-12-31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '0004_case_files'
down_revision: Union[str, Sequence[str], None] = '0003_sources'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('cases', sa.Column('case_file', postgresql.JSONB(), nullable=True))
    op.add_column('cases', sa.Column('file_version', sa.Integer(), server_default='0', nullable=False))
    op.add_column('chunks', sa.Column('in_force', sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column('chunks', 'in_force')
    op.drop_column('cases', 'file_version')
    op.drop_column('cases', 'case_file')

"""store each passage's source and link; a step may have no deadline

Revision ID: 0003_sources
Revises: 0002_pgvector
Create Date: 2026-12-31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '0003_sources'
down_revision: Union[str, Sequence[str], None] = '0002_pgvector'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('ingestion_logs', sa.Column('title', sa.Text(), nullable=True))
    op.add_column('ingestion_logs', sa.Column('publisher', sa.Text(), nullable=True))
    op.add_column('ingestion_logs', sa.Column('source_url', sa.Text(), nullable=True))
    op.add_column('ingestion_logs', sa.Column('retrieved_on', sa.Date(), nullable=True))
    op.add_column('chunks', sa.Column('heading', sa.Text(), nullable=True))
    op.add_column('chunks', sa.Column('page', sa.Integer(), nullable=True))
    op.add_column('chunks', sa.Column('applies_to', postgresql.ARRAY(sa.String()), nullable=True))
    op.alter_column('enforcement_steps', 'deadline_days', existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    # Fails while any step has no deadline: there is no true number to fill in
    op.alter_column('enforcement_steps', 'deadline_days', existing_type=sa.Integer(), nullable=False)
    op.drop_column('chunks', 'applies_to')
    op.drop_column('chunks', 'page')
    op.drop_column('chunks', 'heading')
    op.drop_column('ingestion_logs', 'retrieved_on')
    op.drop_column('ingestion_logs', 'source_url')
    op.drop_column('ingestion_logs', 'publisher')
    op.drop_column('ingestion_logs', 'title')

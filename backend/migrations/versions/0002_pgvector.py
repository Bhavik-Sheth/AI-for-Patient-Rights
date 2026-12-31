"""move vector search to pgvector with 768-number embeddings

Revision ID: 0002_pgvector
Revises: 0001_baseline
Create Date: 2026-12-31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = '0002_pgvector'
down_revision: Union[str, Sequence[str], None] = '0001_baseline'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # chunks is empty, so the new column needs no backfill
    op.add_column('chunks', sa.Column('embedding', Vector(768), nullable=False))
    op.drop_column('chunks', 'qdrant_point_id')
    # Vectors of the old size cannot be converted
    op.drop_column('llm_wiki_entries', 'embedding')
    op.add_column('llm_wiki_entries', sa.Column('embedding', Vector(768), nullable=True))


def downgrade() -> None:
    op.drop_column('llm_wiki_entries', 'embedding')
    op.add_column('llm_wiki_entries', sa.Column('embedding', Vector(1024), nullable=True))
    op.add_column('chunks', sa.Column('qdrant_point_id', sa.UUID(), nullable=False))
    op.drop_column('chunks', 'embedding')

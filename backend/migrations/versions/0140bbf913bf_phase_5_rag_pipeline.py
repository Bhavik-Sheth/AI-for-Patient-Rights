"""phase_5_rag_pipeline

Revision ID: 0140bbf913bf
Revises: 802f7dbca3a2
Create Date: 2026-05-09 14:03:52.583696

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import pgvector.sqlalchemy

# revision identifiers, used by Alembic.
revision: str = '0140bbf913bf'
down_revision: Union[str, Sequence[str], None] = '802f7dbca3a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Step 1: Enable pgvector extension if not already present
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Step 2: Create legal_entities (no FKs to other new tables)
    op.create_table('legal_entities',
        sa.Column('entity_id', sa.UUID(), nullable=False),
        sa.Column('entity_type', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('state_code', sa.Text(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint('entity_id'),
        sa.UniqueConstraint('name')
    )

    # Step 3: Migrate ingestion_logs FIRST so chunks FK can reference job_id
    # Drop old id column, add proper UUID job_id as PK
    op.drop_column('ingestion_logs', 'id')
    op.add_column('ingestion_logs', sa.Column('job_id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')))
    op.create_primary_key('ingestion_logs_pkey', 'ingestion_logs', ['job_id'])
    op.add_column('ingestion_logs', sa.Column('filename', sa.String(), nullable=True))
    op.add_column('ingestion_logs', sa.Column('status', sa.String(), nullable=False, server_default='queued'))
    op.add_column('ingestion_logs', sa.Column('chunks_created', sa.Integer(), nullable=True))
    op.add_column('ingestion_logs', sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True))
    op.add_column('ingestion_logs', sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('ingestion_logs', sa.Column('file_hash', sa.String(), nullable=True))

    # Step 4: Create chunks table (FKs: ingestion_logs.job_id, chunks.chunk_id self-ref)
    op.create_table('chunks',
        sa.Column('chunk_id', sa.UUID(), nullable=False),
        sa.Column('source_doc_id', sa.UUID(), nullable=True),
        sa.Column('chunk_level', sa.Integer(), nullable=False),
        sa.Column('parent_chunk_id', sa.UUID(), nullable=True),
        sa.Column('chunk_text', sa.Text(), nullable=False),
        sa.Column('chunk_text_ts', postgresql.TSVECTOR(),
                  sa.Computed("to_tsvector('english', chunk_text)", persisted=True), nullable=True),
        sa.Column('source_law', sa.Text(), nullable=True),
        sa.Column('section_ref', sa.Text(), nullable=True),
        sa.Column('state_code', sa.String(), nullable=True),
        sa.Column('topic_tags', postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column('authority', sa.Text(), nullable=True),
        sa.Column('enforcement_level', sa.Text(), nullable=True),
        sa.Column('document_type', sa.Text(), nullable=True),
        sa.Column('effective_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('embedding_model', sa.String(), nullable=False),
        sa.Column('qdrant_point_id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['parent_chunk_id'], ['chunks.chunk_id']),
        sa.ForeignKeyConstraint(['source_doc_id'], ['ingestion_logs.job_id']),
        sa.PrimaryKeyConstraint('chunk_id')
    )

    # GIN index for fast tsvector search
    op.create_index('ix_chunks_text_ts', 'chunks', ['chunk_text_ts'], postgresql_using='gin')
    op.create_index('ix_chunks_level', 'chunks', ['chunk_level'])

    # Step 5: Create legal_relationships (FK to legal_entities)
    op.create_table('legal_relationships',
        sa.Column('rel_id', sa.UUID(), nullable=False),
        sa.Column('from_entity', sa.UUID(), nullable=False),
        sa.Column('to_entity', sa.UUID(), nullable=False),
        sa.Column('rel_type', sa.Text(), nullable=False),
        sa.Column('state_code', sa.Text(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['from_entity'], ['legal_entities.entity_id']),
        sa.ForeignKeyConstraint(['to_entity'], ['legal_entities.entity_id']),
        sa.PrimaryKeyConstraint('rel_id')
    )

    # Step 6: Add columns to llm_wiki_entries
    op.add_column('llm_wiki_entries', sa.Column('content', sa.Text(), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('topic_tags', postgresql.ARRAY(sa.String()), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('source_chunk_ids', postgresql.ARRAY(sa.String()), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('confidence_score', sa.Float(), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('reviewed', sa.Boolean(), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('review_notes', sa.Text(), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('embedding', pgvector.sqlalchemy.Vector(1024), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True))
    op.add_column('llm_wiki_entries', sa.Column('version', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('llm_wiki_entries', 'version')
    op.drop_column('llm_wiki_entries', 'created_at')
    op.drop_column('llm_wiki_entries', 'embedding')
    op.drop_column('llm_wiki_entries', 'review_notes')
    op.drop_column('llm_wiki_entries', 'reviewed')
    op.drop_column('llm_wiki_entries', 'confidence_score')
    op.drop_column('llm_wiki_entries', 'source_chunk_ids')
    op.drop_column('llm_wiki_entries', 'topic_tags')
    op.drop_column('llm_wiki_entries', 'content')
    op.drop_index('ix_chunks_level', table_name='chunks')
    op.drop_index('ix_chunks_text_ts', table_name='chunks')
    op.drop_table('legal_relationships')
    op.drop_table('chunks')
    op.drop_column('ingestion_logs', 'file_hash')
    op.drop_column('ingestion_logs', 'completed_at')
    op.drop_column('ingestion_logs', 'started_at')
    op.drop_column('ingestion_logs', 'chunks_created')
    op.drop_column('ingestion_logs', 'status')
    op.drop_column('ingestion_logs', 'filename')
    op.drop_constraint('ingestion_logs_pkey', 'ingestion_logs', type_='primary')
    op.drop_column('ingestion_logs', 'job_id')
    op.add_column('ingestion_logs', sa.Column('id', sa.VARCHAR(), autoincrement=False, nullable=False))
    op.drop_table('legal_entities')

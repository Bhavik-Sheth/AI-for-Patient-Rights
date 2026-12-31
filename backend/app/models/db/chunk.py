from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, JSON, Computed, Index
from sqlalchemy.dialects.postgresql import UUID, ARRAY, TSVECTOR
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from app.models.db.base import Base
import uuid

class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index("ix_chunks_text_ts", "chunk_text_ts", postgresql_using="gin"),
        Index("ix_chunks_level", "chunk_level"),
    )
    
    chunk_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_doc_id = Column(UUID(as_uuid=True), ForeignKey("ingestion_logs.job_id"), nullable=True) # Will define ingestion_logs.job_id
    chunk_level = Column(Integer, nullable=False) # 1, 2, 3
    parent_chunk_id = Column(UUID(as_uuid=True), ForeignKey("chunks.chunk_id"), nullable=True)
    chunk_text = Column(Text, nullable=False)
    
    # TSVECTOR generation might need specific text or raw SQL in migrations, but we can declare it here for completeness
    chunk_text_ts = Column(TSVECTOR, Computed("to_tsvector('english', chunk_text)", persisted=True))
    
    source_law = Column(Text, nullable=True)
    section_ref = Column(Text, nullable=True)
    state_code = Column(String, nullable=True)
    topic_tags = Column(ARRAY(String), nullable=True)
    authority = Column(Text, nullable=True)
    enforcement_level = Column(Text, nullable=True)
    document_type = Column(Text, nullable=True)
    effective_date = Column(DateTime(timezone=True), nullable=True)
    embedding_model = Column(String, nullable=False)
    
    embedding = Column(Vector(768), nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

from sqlalchemy import Column, String, DateTime, Text, Float, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from app.models.db.base import Base
import uuid

class LlmWikiEntry(Base):
    __tablename__ = "llm_wiki_entries"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False)
    content = Column(Text, nullable=True)
    topic_tags = Column(ARRAY(String), nullable=True)
    source_chunk_ids = Column(ARRAY(String), nullable=True)
    confidence_score = Column(Float, nullable=True)
    reviewed = Column(Boolean, default=False)
    review_notes = Column(Text, nullable=True)
    embedding = Column(Vector(1024), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    version = Column(String, nullable=True, default="1")

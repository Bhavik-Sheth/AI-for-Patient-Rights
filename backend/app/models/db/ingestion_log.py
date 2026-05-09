from sqlalchemy import Column, String, DateTime, Text, JSON, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.models.db.base import Base
import uuid

class IngestionLog(Base):
    __tablename__ = "ingestion_logs"
    
    job_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String, nullable=True)
    status = Column(String, nullable=False, default="queued")
    chunks_created = Column(Integer, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    file_hash = Column(String, nullable=True) # for sha256

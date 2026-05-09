from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, Boolean, JSON
from sqlalchemy.sql import func
from app.models.db.base import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class PdfExport(Base):
    __tablename__ = "pdf_exports"
    
    export_id = Column(String, primary_key=True, default=generate_uuid, index=True)
    case_id = Column(String, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False)
    storage_key = Column(String, nullable=False)
    filename = Column(String, nullable=False)
    download_url = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    include_flags = Column(JSON, nullable=False)
    file_size_bytes = Column(Integer, nullable=True)
    purged = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

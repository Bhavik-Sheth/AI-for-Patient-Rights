from sqlalchemy import Column, String, DateTime, Text, Boolean
from sqlalchemy.sql import func
from app.models.db.base import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class PdfTemplate(Base):
    __tablename__ = "pdf_templates"
    
    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    version_tag = Column(String, nullable=False, unique=True)
    content = Column(Text, nullable=False)
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

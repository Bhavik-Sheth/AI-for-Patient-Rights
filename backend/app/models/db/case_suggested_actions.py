from sqlalchemy import Column, String, ForeignKey, DateTime, JSON, Boolean, func
from sqlalchemy.orm import relationship
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class CaseSuggestedActions(Base):
    __tablename__ = "case_suggested_actions"

    suggestion_id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"), nullable=False)
    
    suggested_actions = Column(JSON, nullable=False)
    patient_edits = Column(JSON, nullable=True)
    
    acknowledged = Column(Boolean, default=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    generated_at = Column(DateTime(timezone=True), server_default=func.now())

    case = relationship("Case", backref="suggested_actions")

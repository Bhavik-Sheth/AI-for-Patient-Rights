from sqlalchemy import Column, String, ForeignKey, DateTime, Text, func
from sqlalchemy.orm import relationship
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class UserEnforcementProgress(Base):
    __tablename__ = "user_enforcement_progress"

    progress_id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"), nullable=False)
    step_id = Column(String, ForeignKey("enforcement_steps.step_id"), nullable=False)
    
    status = Column(String, default="pending", nullable=False) # pending, acknowledged, in_progress, done, skipped, overdue
    step_activated_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)

    case = relationship("Case", backref="enforcement_progress")
    step = relationship("EnforcementStep")

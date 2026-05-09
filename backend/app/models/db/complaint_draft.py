from sqlalchemy import Column, String, ForeignKey, DateTime, JSON, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class ComplaintDraft(Base):
    __tablename__ = "complaint_drafts"

    draft_id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"), nullable=False)
    template_id = Column(String, ForeignKey("complaint_templates.template_id"), nullable=False)
    
    status = Column(String, default="draft", nullable=False) # incomplete, draft, finalized, sent
    variables_used = Column(JSON, default=dict)
    missing_variables = Column(JSON, default=list)
    rendered_letter = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    finalized_at = Column(DateTime(timezone=True), nullable=True)
    deleted = Column(Boolean, default=False)

    case = relationship("Case", backref="complaint_drafts")
    template = relationship("ComplaintTemplate")

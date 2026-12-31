from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.models.db.base import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Case(Base):
    __tablename__ = "cases"

    case_id = Column(String, primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String, ForeignKey("user_profiles.user_id"), nullable=True) # Nullable for anonymous users
    session_id = Column(String, nullable=True) # For anonymous users
    name = Column(String, nullable=False, default="New Case")
    state_code = Column(String, nullable=True)
    hospital_type = Column(String, nullable=True)
    grievance_type = Column(String, nullable=True)
    status = Column(String, default="active")
    case_file = Column(JSONB(none_as_null=True), nullable=True)  # the app's CaseFile, once saved to an account
    file_version = Column(Integer, nullable=False, default=0, server_default="0")
    last_activity = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    queries = relationship("QueryLog", back_populates="case")
    timeline_events = relationship("CaseTimelineEvent", back_populates="case", order_by="CaseTimelineEvent.created_at")
    attachments = relationship("CaseAttachment", backref="case", order_by="CaseAttachment.created_at")
    pdf_exports = relationship("PdfExport", backref="case", order_by="PdfExport.created_at")

class QueryLog(Base):
    __tablename__ = "case_queries"

    query_id = Column(String, primary_key=True, default=generate_uuid, index=True)
    case_id = Column(String, ForeignKey("cases.case_id"), nullable=False)
    user_query = Column(Text, nullable=False)
    llm_response = Column(Text, nullable=False) # JSON string of structured response
    retrieval_used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    case = relationship("Case", back_populates="queries")

class CaseTimelineEvent(Base):
    __tablename__ = "case_timeline_events"

    event_id = Column(String, primary_key=True, default=generate_uuid, index=True)
    case_id = Column(String, ForeignKey("cases.case_id"), nullable=False)
    event_type = Column(String, nullable=False) # e.g., 'case_created', 'query_submitted'
    event_data = Column(Text, nullable=True) # JSON payload
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    case = relationship("Case", back_populates="timeline_events")

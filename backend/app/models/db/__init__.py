from app.models.db.base import Base
from app.models.db.user_profile import UserProfile
from app.models.db.case import Case, QueryLog, CaseTimelineEvent
from app.models.db.core import PromptVersion, UserNotification

# Phase 2+ placeholders for Alembic
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Integer, Boolean
from sqlalchemy.sql import func
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class EnforcementPathway(Base):
    __tablename__ = "enforcement_pathways"
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)

class EnforcementStep(Base):
    __tablename__ = "enforcement_steps"
    id = Column(String, primary_key=True, default=generate_uuid)
    pathway_id = Column(String, ForeignKey("enforcement_pathways.id"))
    name = Column(String, nullable=False)

class EnforcementAuthority(Base):
    __tablename__ = "enforcement_authorities"
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)

class ComplaintTemplate(Base):
    __tablename__ = "complaint_templates"
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)

class UserEnforcementProgress(Base):
    __tablename__ = "user_enforcement_progress"
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"))

class CaseSuggestedAction(Base):
    __tablename__ = "case_suggested_actions"
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"))

class ComplaintDraft(Base):
    __tablename__ = "complaint_drafts"
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"))

class LlmWikiEntry(Base):
    __tablename__ = "llm_wiki_entries"
    id = Column(String, primary_key=True, default=generate_uuid)
    title = Column(String, nullable=False)

class IngestionLog(Base):
    __tablename__ = "ingestion_logs"
    id = Column(String, primary_key=True, default=generate_uuid)

class ScheduledJobRun(Base):
    __tablename__ = "scheduled_job_runs"
    id = Column(String, primary_key=True, default=generate_uuid)

class CaseAttachment(Base):
    __tablename__ = "case_attachments"
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey("cases.case_id"))


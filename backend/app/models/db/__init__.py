from app.models.db.base import Base
from app.models.db.user_profile import UserProfile
from app.models.db.case import Case, QueryLog, CaseTimelineEvent
from app.models.db.core import PromptVersion, UserNotification

# Phase 2 models
from app.models.db.enforcement_pathway import EnforcementPathway
from app.models.db.enforcement_authority import EnforcementAuthority
from app.models.db.enforcement_step import EnforcementStep
from app.models.db.user_enforcement_progress import UserEnforcementProgress
from app.models.db.case_suggested_actions import CaseSuggestedActions

# Phase 3 models
from app.models.db.complaint_template import ComplaintTemplate
from app.models.db.complaint_draft import ComplaintDraft

# Phase 4 models
from app.models.db.case_attachment import CaseAttachment
from app.models.db.pdf_export import PdfExport
from app.models.db.pdf_template import PdfTemplate

# Phase 5 models
from app.models.db.chunk import Chunk
from app.models.db.legal_entity import LegalEntity
from app.models.db.legal_relationship import LegalRelationship
from app.models.db.llm_wiki_entry import LlmWikiEntry
from app.models.db.ingestion_log import IngestionLog

# Scheduled job placeholder (since we don't have a dedicated file yet)
from sqlalchemy import Column, String
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class ScheduledJobRun(Base):
    __tablename__ = "scheduled_job_runs"
    id = Column(String, primary_key=True, default=generate_uuid)

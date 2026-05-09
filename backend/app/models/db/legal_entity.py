from sqlalchemy import Column, String, DateTime, Text, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from app.models.db.base import Base
import uuid

class LegalEntity(Base):
    __tablename__ = "legal_entities"
    
    entity_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type = Column(Text, nullable=False) # 'law' | 'right' | 'authority' | 'enforcement_body'
    name = Column(Text, nullable=False, unique=True)
    description = Column(Text, nullable=True)
    state_code = Column(Text, nullable=True)
    metadata_json = Column("metadata", JSONB, default=dict)

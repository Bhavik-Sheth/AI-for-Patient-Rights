from sqlalchemy import Column, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from app.models.db.base import Base
import uuid

class LegalRelationship(Base):
    __tablename__ = "legal_relationships"
    
    rel_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    from_entity = Column(UUID(as_uuid=True), ForeignKey("legal_entities.entity_id"), nullable=False)
    to_entity = Column(UUID(as_uuid=True), ForeignKey("legal_entities.entity_id"), nullable=False)
    rel_type = Column(Text, nullable=False)
    state_code = Column(Text, nullable=True)
    metadata_json = Column("metadata", JSONB, default=dict)

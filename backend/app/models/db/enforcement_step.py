from sqlalchemy import Column, String, Text, ForeignKey, Integer, JSON
from sqlalchemy.orm import relationship
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class EnforcementStep(Base):
    __tablename__ = "enforcement_steps"

    step_id = Column(String, primary_key=True, default=generate_uuid)
    pathway_id = Column(String, ForeignKey("enforcement_pathways.pathway_id"), nullable=False)
    authority_id = Column(String, ForeignKey("enforcement_authorities.authority_id"), nullable=False)
    
    step_order = Column(Integer, nullable=False)
    action_description = Column(Text, nullable=False)
    deadline_days = Column(Integer, nullable=True)  # null: no legal time limit
    template_id = Column(String, nullable=True)
    legal_basis = Column(JSON, nullable=True)

    pathway = relationship("EnforcementPathway", back_populates="steps")
    authority = relationship("EnforcementAuthority")

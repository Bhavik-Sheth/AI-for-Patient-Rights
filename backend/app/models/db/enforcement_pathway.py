from sqlalchemy import Column, String, Text, ForeignKey, JSON, Integer
from sqlalchemy.orm import relationship
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class EnforcementPathway(Base):
    __tablename__ = "enforcement_pathways"

    pathway_id = Column(String, primary_key=True, default=generate_uuid)
    pathway_name = Column(String, nullable=False)
    grievance_type = Column(String, nullable=False)
    state_code = Column(String, nullable=True) # NULL means national fallback
    applicable_laws = Column(JSON, default=list)

    steps = relationship("EnforcementStep", back_populates="pathway", order_by="EnforcementStep.step_order", cascade="all, delete-orphan")

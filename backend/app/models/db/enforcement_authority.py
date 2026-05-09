from sqlalchemy import Column, String, Text, JSON
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class EnforcementAuthority(Base):
    __tablename__ = "enforcement_authorities"

    authority_id = Column(String, primary_key=True, default=generate_uuid)
    authority_name = Column(String, nullable=False, unique=True)
    authority_type = Column(String, nullable=False) # e.g., 'hospital', 'state_body', 'central_body'
    jurisdiction_desc = Column(Text, nullable=True)
    contact_info = Column(JSON, nullable=True) # address, phone, portal_url

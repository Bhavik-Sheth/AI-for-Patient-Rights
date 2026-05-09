from sqlalchemy import Column, String, Text, JSON, Boolean
import uuid

from .base import Base

def generate_uuid():
    return str(uuid.uuid4())

class ComplaintTemplate(Base):
    __tablename__ = "complaint_templates"

    template_id = Column(String, primary_key=True, default=generate_uuid)
    template_name = Column(String, nullable=False)
    authority_name = Column(String, nullable=False)
    grievance_type = Column(String, nullable=False)
    state_code = Column(String, nullable=True)
    required_variables = Column(JSON, nullable=False)
    template_body = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    version = Column(String, default="1.0")

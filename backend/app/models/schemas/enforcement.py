from pydantic import BaseModel
from typing import List, Optional, Any
from datetime import datetime

class LegalBasisSchema(BaseModel):
    law: str
    section: Optional[str] = None

class ContactInfoSchema(BaseModel):
    address: Optional[str] = None
    phone: Optional[str] = None
    portal_url: Optional[str] = None

class AuthoritySchema(BaseModel):
    authority_name: str
    authority_type: str
    contact_info: Optional[ContactInfoSchema] = None
    jurisdiction_desc: Optional[str] = None

class EnforcementStepSchema(BaseModel):
    step_id: str
    step_order: int
    action_description: str
    authority: AuthoritySchema
    deadline_days: int | None  # None: no legal time limit
    deadline_date: Optional[str] = None
    days_remaining: Optional[int] = None
    is_overdue: bool = False
    status: str
    template_id: Optional[str] = None
    legal_basis: Optional[LegalBasisSchema] = None
    progress_id: Optional[str] = None
    notes: Optional[str] = None

class EnforcementPathwayResponse(BaseModel):
    pathway_id: str
    pathway_name: str
    grievance_type: str
    estimated_resolution_days: int | None
    current_step_order: Optional[int] = None
    steps: List[EnforcementStepSchema]

class EnforceRequest(BaseModel):
    grievance_type: str
    state_code: Optional[str] = None
    case_id: str
    query_id: Optional[str] = None

class StepUpdateRequest(BaseModel):
    status: str
    notes: Optional[str] = None

class StepUpdateResponse(BaseModel):
    updated_step: dict
    next_step_activated: Optional[dict] = None

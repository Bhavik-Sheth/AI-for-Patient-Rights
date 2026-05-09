from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime

class DraftVariableSchema(BaseModel):
    key: str
    label: str
    type: str

class ComplaintDraftSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    draft_id: str
    template_name: Optional[str] = None
    authority_name: Optional[str] = None
    status: str
    created_at: datetime

class ComplaintDraftDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    draft_id: str
    case_id: str
    template_id: str
    template_name: Optional[str] = None
    authority_name: Optional[str] = None
    status: str
    variables_used: Dict[str, Any]
    missing_variables: List[DraftVariableSchema]
    rendered_letter: Optional[str] = None
    filing_instructions: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    finalized_at: Optional[datetime] = None

class DraftCreateRequest(BaseModel):
    template_id: str
    case_id: str
    variables: Optional[Dict[str, Any]] = None

class DraftUpdateRequest(BaseModel):
    variables: Optional[Dict[str, Any]] = None
    action: Optional[str] = None # 'finalize'

class DraftStatusUpdateRequest(BaseModel):
    status: str # 'sent'

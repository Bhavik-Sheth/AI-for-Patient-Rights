from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Any
from datetime import datetime
from app.models.schemas.enforcement import EnforcementPathwayResponse
from app.models.schemas.suggestion import SuggestionResponse

class CaseSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    case_id: str
    name: str
    state_code: Optional[str] = None
    hospital_type: Optional[str] = None
    grievance_type: Optional[str] = None
    status: str
    last_activity: datetime
    created_at: datetime

class CaseListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    cases: List[CaseSummaryResponse]
    total: int

class CaseCreateRequest(BaseModel):
    name: Optional[str] = "New Case"
    state_code: Optional[str] = None
    session_id: Optional[str] = None

class CaseUpdateRequest(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None

class QueryLogResponse(BaseModel):
    query_id: str
    user_query: str
    llm_response: str
    created_at: datetime

class CaseDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    case_id: str
    name: str
    state_code: Optional[str] = None
    hospital_type: Optional[str] = None
    grievance_type: Optional[str] = None
    status: str
    last_activity: datetime
    created_at: datetime
    queries: List[QueryLogResponse] = []
    enforcement: Optional[EnforcementPathwayResponse] = None
    suggested_actions: Optional[SuggestionResponse] = None
    drafts: List[dict] = [] # Updated for Phase 3
    attachments: List[dict] = [] # Updated for Phase 4
    wiki_entries: List[str] = [] # Placeholder for Phase 5

class TimelineEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    event_id: str
    event_type: str
    event_data: Optional[str] = None
    created_at: datetime

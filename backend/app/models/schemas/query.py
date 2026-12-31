from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class UserContext(BaseModel):
    hospital_type: Optional[str] = Field(None, max_length=200)
    incident_date: Optional[str] = Field(None, max_length=200)

class QueryRequest(BaseModel):
    # Redaction time grows with length, and it blocks the event loop
    query: str = Field(max_length=4000)
    state_code: str = Field(max_length=50)
    case_id: Optional[str] = None
    session_id: Optional[str] = None
    user_context: Optional[UserContext] = None

class LegalBasis(BaseModel):
    law: str
    section: str
    description: str

class EnforcementStepSchema(BaseModel):
    step_order: int
    action: str
    authority: str
    deadline_days: int | None = None
    template_id: Optional[str] = None

class QueryResponse(BaseModel):
    query_id: str
    case_id: str
    rights_identified: List[str]
    legal_basis: List[LegalBasis]
    enforcement_steps: List[EnforcementStepSchema]
    sources_cited: List[str] = []
    confidence_score: float = 0.0
    wiki_entries_used: List[str] = []
    disclaimer: str = "This is legal information, not legal advice. Consult a qualified advocate for court proceedings."
    generated_at: datetime

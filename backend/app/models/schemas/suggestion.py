from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class SuggestedActionItem(BaseModel):
    order: int
    action_text: str
    linked_step_id: Optional[str] = None
    editable: bool = True

class SuggestionResponse(BaseModel):
    suggestion_id: str
    case_id: str
    suggested_actions: List[SuggestedActionItem]
    generated_at: datetime

class SuggestActionsRequest(BaseModel):
    query_id: Optional[str] = None

class EditedActionItem(BaseModel):
    order: int
    patient_edited_text: str

class AcknowledgeRequest(BaseModel):
    suggestion_id: str
    patient_edited_actions: List[EditedActionItem]

class AcknowledgeResponse(BaseModel):
    acknowledged: bool
    enforcement_step_advanced_to: Optional[str] = None
    new_step_status: Optional[str] = None
    timeline_event_id: Optional[str] = None

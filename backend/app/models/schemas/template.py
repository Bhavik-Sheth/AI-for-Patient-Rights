from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Any

class TemplateVariableSchema(BaseModel):
    key: str
    label: str
    type: str
    required: bool

class ComplaintTemplateSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    template_id: str
    template_name: str
    authority_name: str
    grievance_type: str
    state_code: Optional[str] = None
    required_variables: List[TemplateVariableSchema]
    description: Optional[str] = None

class TemplateListResponse(BaseModel):
    templates: List[ComplaintTemplateSchema]
    total: int

from pydantic import AfterValidator, BaseModel, ConfigDict
from typing import Annotated, List, Optional, Dict, Any
from datetime import datetime

MAX_VARIABLES = 100
MAX_VALUE_LENGTH = 4000
MAX_NAME_LENGTH = 200  # each word of a name becomes a redaction pattern

def _check_variables(variables: Dict[str, Any]) -> Dict[str, Any]:
    if len(variables) > MAX_VARIABLES:
        raise ValueError(f"At most {MAX_VARIABLES} variables are allowed")
    for key, value in variables.items():
        limit = MAX_NAME_LENGTH if key.endswith("_name") else MAX_VALUE_LENGTH
        if len(str(value)) > limit:
            raise ValueError(f"A variable is longer than {limit} characters")
    return variables

DraftVariables = Annotated[Dict[str, Any], AfterValidator(_check_variables)]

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
    variables: Optional[DraftVariables] = None

class DraftUpdateRequest(BaseModel):
    variables: Optional[DraftVariables] = None
    action: Optional[str] = None # 'finalize'

class DraftStatusUpdateRequest(BaseModel):
    status: str # 'sent'

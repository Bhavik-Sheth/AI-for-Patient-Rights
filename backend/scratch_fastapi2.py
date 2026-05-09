import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.models.db.case import Case
from app.models.schemas.case import CaseSummaryResponse, CaseListResponse

app = FastAPI()

class MockCase:
    def __init__(self):
        from datetime import datetime
        self.case_id = "123"
        self.name = "Test Case"
        self.state_code = "MH"
        self.hospital_type = None
        self.grievance_type = None
        self.status = "active"
        self.last_activity = datetime.now()
        self.created_at = datetime.now()

@app.get("/case_single", response_model=CaseSummaryResponse)
def get_case():
    return MockCase()

client = TestClient(app)

if __name__ == "__main__":
    response = client.get("/case_single")
    print(f"Status: {response.status_code}")
    print(f"Body: {response.text}")

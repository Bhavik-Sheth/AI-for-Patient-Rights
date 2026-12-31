import pytest
from sqlalchemy import func, select

from app.main import app
from app.models.db.case import Case
from app.services.query_pipeline import QueryPipeline

CASE = "/api/v1/cases/{case_id}"

# Every route with {case_id}
SWEEP = [
    ("GET", CASE),
    ("PATCH", CASE),
    ("GET", CASE + "/timeline"),
    ("POST", CASE + "/attachments/upload-url"),
    ("POST", CASE + "/attachments/confirm"),
    ("GET", CASE + "/attachments"),
    ("PATCH", CASE + "/attachments/{attachment_id}"),
    ("DELETE", CASE + "/attachments/{attachment_id}"),
    ("GET", CASE + "/attachments/{attachment_id}/download-url"),
    ("POST", CASE + "/export"),
    ("GET", CASE + "/drafts"),
    ("GET", CASE + "/drafts/{draft_id}"),
    ("PATCH", CASE + "/drafts/{draft_id}"),
    ("PATCH", CASE + "/drafts/{draft_id}/status"),
    ("DELETE", CASE + "/drafts/{draft_id}"),
    ("GET", CASE + "/enforcement"),
    ("PATCH", CASE + "/enforcement/steps/{step_id}"),
    ("POST", CASE + "/suggest-actions"),
    ("POST", CASE + "/acknowledge"),
]


def fill(path: str, case_id: str) -> str:
    return path.format(case_id=case_id, attachment_id="x", draft_id="x", step_id="x")


@pytest.mark.parametrize("method,path", SWEEP)
async def test_other_user_gets_404(client, auth, case_of_a, method, path):
    r = await client.request(method, fill(path, case_of_a), json={}, headers=auth("user-b"))
    assert r.status_code == 404
    assert r.json()["detail"] == "Case not found"


@pytest.mark.parametrize("method,path", SWEEP)
async def test_no_token_gets_401(client, case_of_a, method, path):
    r = await client.request(method, fill(path, case_of_a), json={})
    assert r.status_code == 401


def test_sweep_covers_every_case_route():
    paths = app.openapi()["paths"]
    assert {(m.upper(), p) for p, ops in paths.items() if "{case_id}" in p for m in ops} == set(SWEEP)


@pytest.mark.parametrize("path", [CASE + s for s in ("", "/timeline", "/attachments", "/drafts", "/enforcement")])
async def test_owner_gets_200(client, auth, case_of_a, path):
    r = await client.get(fill(path, case_of_a), headers=auth("user-a"))
    assert r.status_code == 200


@pytest.mark.parametrize("path,body", [
    ("/api/v1/enforce", {"grievance_type": "billing", "state_code": "MH"}),
    ("/api/v1/draft-complaint", {"template_id": "x"}),
    ("/api/v1/query", {"query": "q", "state_code": "MH"}),
])
async def test_case_id_in_body(client, auth, case_of_a, path, body):
    b = {**body, "case_id": case_of_a}
    r = await client.post(path, json=b, headers=auth("user-b"))
    assert r.status_code == 404 and r.json()["detail"] == "Case not found"
    assert (await client.post(path, json=b)).status_code == 401


@pytest.fixture
def no_llm(monkeypatch):
    async def stream(request, case_id, db):
        yield "answer"

    monkeypatch.setattr(QueryPipeline, "process_query_stream", stream)


async def test_query_with_unknown_case_makes_no_case(client, auth, db, no_llm):
    body = {"query": "q", "state_code": "MH", "case_id": "missing"}
    r = await client.post("/api/v1/query", json=body, headers=auth("user-a"))
    assert r.status_code == 404
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


async def test_query_uses_own_case_or_makes_one(client, auth, db, case_of_a, no_llm):
    body = {"query": "q", "state_code": "MH"}
    r = await client.post("/api/v1/query", json={**body, "case_id": case_of_a}, headers=auth("user-a"))
    assert r.text == f'{{"case_id": "{case_of_a}"}}\nanswer'

    # First call of a user with no profile yet
    r = await client.post("/api/v1/query", json=body, headers=auth("user-c"))
    assert r.status_code == 200
    assert await db.scalar(select(func.count()).select_from(Case).where(Case.user_id == "user-c")) == 1

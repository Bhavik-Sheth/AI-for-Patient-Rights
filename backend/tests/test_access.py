import pytest
from sqlalchemy import func, select

from app.main import app
from app.models.db import CaseAttachment, CaseSuggestedActions, ComplaintDraft, ComplaintTemplate
from app.models.db.case import Case
from app.services.query_pipeline import QueryPipeline
from app.services.storage_service import storage_service

CASE = "/api/v1/cases/{case_id}"
CASE_FILE = "/api/v1/case-files/{case_id}"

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
    ("GET", CASE_FILE),
    ("PUT", CASE_FILE),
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


async def test_other_users_child_ids_are_refused(client, auth, db, case_of_a, monkeypatch):
    """user-b passes the case gate with their own case, then names user-a's rows."""
    async def stored(*args):
        return "leaked"

    monkeypatch.setattr(storage_service, "generate_presigned_get", stored)
    monkeypatch.setattr(storage_service, "object_size", stored)

    template = ComplaintTemplate(
        template_name="t", authority_name="a", grievance_type="billing", required_variables=[], template_body="b"
    )
    attachment = CaseAttachment(
        case_id=case_of_a, original_filename="a.pdf", file_type="application/pdf",
        file_size_bytes=1, storage_key="k", upload_confirmed=True, notes="a's note",
    )
    suggestion = CaseSuggestedActions(case_id=case_of_a, suggested_actions=[])
    db.add_all([template, attachment, suggestion])
    await db.flush()
    draft = ComplaintDraft(case_id=case_of_a, template_id=template.template_id, rendered_letter="a's letter")
    db.add(draft)
    await db.commit()

    r = await client.post("/api/v1/cases", json={"name": "B's case"}, headers=auth("user-b"))
    base = f"/api/v1/cases/{r.json()['case_id']}"
    att = f"{base}/attachments/{attachment.id}"
    dr = f"{base}/drafts/{draft.draft_id}"
    calls = [
        ("GET", f"{att}/download-url", None, 404),
        ("PATCH", att, {"notes": "b"}, 404),
        ("DELETE", att, None, 404),
        ("POST", f"{base}/attachments/confirm", {"attachment_id": attachment.id, "file_size_bytes": 1}, 404),
        ("GET", dr, None, 404),
        ("PATCH", dr, {"action": "finalize"}, 400),
        ("PATCH", f"{dr}/status", {"status": "sent"}, 400),
        ("DELETE", dr, None, 404),
        ("POST", f"{base}/acknowledge", {"suggestion_id": suggestion.suggestion_id, "patient_edited_actions": []}, 404),
    ]
    for method, url, body, status in calls:
        r = await client.request(method, url, json=body, headers=auth("user-b"))
        assert r.status_code == status, (method, url, r.text)

    for row in (attachment, draft, suggestion):
        await db.refresh(row)
    assert (attachment.notes, attachment.deleted) == ("a's note", False)
    assert (draft.status, draft.deleted, draft.finalized_at) == ("draft", False, None)
    assert not suggestion.acknowledged

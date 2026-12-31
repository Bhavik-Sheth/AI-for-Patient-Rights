import pytest

from app.config import settings
from app.models.db import LlmWikiEntry

# The bodies are empty or rejected early, so no request can reach an outside service
ADMIN_ROUTES = [
    ("POST", "/api/v1/ingest", None),
    ("GET", "/api/v1/ingest/jobs", None),
    ("POST", "/api/v1/ingest/firecrawl", {"url": "https://example.com/x"}),
    ("PATCH", "/api/v1/wiki/entries/w1", {"reviewed": True}),
]


@pytest.fixture
async def unreviewed_entry(db):
    db.add(LlmWikiEntry(id="w1", title="t", content="c", reviewed=False))
    await db.commit()
    return "w1"


@pytest.fixture
def admin(monkeypatch, auth):
    monkeypatch.setattr(settings, "ADMIN_USER_IDS", "someone-else, admin-1")
    return auth("admin-1")


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
async def test_admin_routes_need_a_token(client, unreviewed_entry, method, path, body):
    assert (await client.request(method, path, json=body)).status_code == 401


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
async def test_admin_routes_reject_normal_users(client, auth, unreviewed_entry, method, path, body):
    r = await client.request(method, path, json=body, headers=auth("user-a"))
    assert r.status_code == 403


async def test_unreviewed_wiki_entries_are_hidden(client, auth, unreviewed_entry):
    listed = await client.get("/api/v1/wiki/entries?reviewed=false", headers=auth("user-a"))
    assert listed.status_code == 403
    assert (await client.get(f"/api/v1/wiki/entries/{unreviewed_entry}")).status_code == 404


async def test_unreviewed_wiki_entries_are_hidden_from_other_callers(client, auth, unreviewed_entry):
    assert (await client.get("/api/v1/wiki/entries?reviewed=false")).status_code == 401
    signed_in = await client.get(f"/api/v1/wiki/entries/{unreviewed_entry}", headers=auth("user-a"))
    assert signed_in.status_code == 404
    assert (await client.get("/api/v1/wiki/entries")).json() == {"entries": []}


async def test_admin_reviews_an_entry_which_becomes_public(client, admin, unreviewed_entry):
    pending = await client.get("/api/v1/wiki/entries?reviewed=false", headers=admin)
    assert [e["entry_id"] for e in pending.json()["entries"]] == [unreviewed_entry]
    path = f"/api/v1/wiki/entries/{unreviewed_entry}"
    assert (await client.get(path, headers=admin)).status_code == 200

    assert (await client.patch(path, json={"reviewed": True}, headers=admin)).status_code == 200

    assert (await client.get(path)).status_code == 200
    public = await client.get("/api/v1/wiki/entries")
    assert [e["entry_id"] for e in public.json()["entries"]] == [unreviewed_entry]


async def test_admin_can_list_ingestion_jobs(client, admin):
    r = await client.get("/api/v1/ingest/jobs", headers=admin)
    assert r.status_code == 200 and r.json() == {"jobs": []}

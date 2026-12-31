import asyncio
import json
import logging
import uuid

import pytest
from sqlalchemy import func, select

from app.models.db.case import Case
from app.services.storage_service import storage_service

URL = "/api/v1/case-files"
TEXT = {"en": "You can ask for the bill", "hi": None}
SOURCE = {"chunk_id": "c-1", "title": "A rule", "section": None, "url": "https://example.test/a", "checked_on": "2026-12-29"}
AT = "2026-12-31T10:00:00.000Z"  # as Dart writes it


def case_file(case_id: str | None = None, **fields) -> dict:
    """What the Flutter app's CaseFile.toJson sends, with made-up data."""
    return {
        "schema": 1,
        "case_id": case_id or str(uuid.uuid4()),
        "title": "Sample Hospital discharge",
        "created_at": AT,
        "facts": {
            "state_code": "MH", "city": None, "hospital_name": "Sample Hospital", "hospital_type": "private",
            "fit_to_leave": "yes", "under_treatment": None, "threatened": "no", "insurance": "unknown",
            "situation": "discharge_held", "patient_name": "Test Patient", "user_name": "Test User",
            "relation": "father", "bill_amount": 125000, "incident_at": None,
        },
        "claims": [{"id": "k1", "kind": "right", "text": TEXT, "quote": "the exact words", "hours": None, "source": SOURCE}],
        "plan": [{"id": "p1", "when": "now", "text": TEXT, "claim_ids": ["k1"], "done": True}],
        "desk_cards": [{"id": "d1", "title": TEXT, "lines": [TEXT], "claim_ids": ["k1"], "quote": "q", "source": SOURCE}],
        "ladder": [{"id": "r1", "order": 1, "who": TEXT, "how": TEXT, "move_up_when": TEXT,
                    "phone": None, "url": None, "checked_on": None}],
        "drafts": [{"id": "f1", "to": "The hospital", "subject": "Discharge", "body": "Dear [blank]", "claim_ids": []}],
        "actions": [{"id": "a1", "type": "call", "label": TEXT, "payload": {"phone": "112"}}],
        "timers": [{"id": "t1", "action_id": "a1", "started_at": AT, "due_at": AT, "text": TEXT, "state": "running"}],
        "timeline": [{"id": "e1", "at": AT, "type": "photo", "text": "", "staff_name": None,
                      "photo_id": "ph1", "attachment_id": None}],
        "messages": [{"at": AT, "role": "user", "text": "They will not let us go"}],
        "agent_steps": [{"id": "s1", "at": AT, "tool": "check", "summary": "Checked 1 claim", "ok": True}],
        **fields,
    }


async def put(client, headers, file: dict, base_version: int = 0, case_id: str | None = None):
    body = {"base_version": base_version, "case": file}
    return await client.put(f"{URL}/{case_id or file['case_id']}", json=body, headers=headers)


async def test_put_then_get_returns_the_file_as_sent(client, auth):
    file = case_file(added_by_a_newer_app={"a": [1, 2.5]})
    # Fields the server does not know, inside the objects, are kept too
    file["facts"]["new_fact"] = "kept"
    file["timeline"][0]["new_field"] = "kept"
    file["claims"][0]["source"] = {**SOURCE, "new_field": "kept"}

    r = await put(client, auth("user-a"), file)

    assert (r.status_code, r.json()) == (200, {"version": 1})
    r = await client.get(f"{URL}/{file['case_id']}", headers=auth("user-a"))
    assert (r.status_code, r.json()) == (200, {"version": 1, "case": file})


async def test_the_next_put_replaces_the_file(client, auth):
    file = case_file()
    await put(client, auth("user-a"), file)

    r = await put(client, auth("user-a"), {**file, "title": "New title"}, base_version=1)

    assert r.json() == {"version": 2}
    r = await client.get(f"{URL}/{file['case_id']}", headers=auth("user-a"))
    assert (r.json()["version"], r.json()["case"]["title"]) == (2, "New title")


@pytest.mark.parametrize("base_version", [0, 1, 7])
async def test_stale_base_version_gets_409_and_changes_nothing(client, auth, base_version):
    file = case_file()
    await put(client, auth("user-a"), file)
    await put(client, auth("user-a"), file, base_version=1)  # now at version 2

    r = await put(client, auth("user-a"), {**file, "title": "Stale"}, base_version=base_version)

    assert (r.status_code, r.json()) == (409, {"detail": {"code": "version_conflict", "version": 2}})
    saved = (await client.get(f"{URL}/{file['case_id']}", headers=auth("user-a"))).json()
    assert (saved["version"], saved["case"]) == (2, file)


async def test_two_creates_at_once_give_one_200_and_one_409(client, auth, db):
    for _ in range(5):
        file = case_file()
        answers = await asyncio.gather(
            put(client, auth("user-a"), file), put(client, auth("user-a"), {**file, "title": "Other"})
        )
        assert sorted(r.status_code for r in answers) == [200, 409]
    assert await db.scalar(select(func.count()).select_from(Case)) == 5


async def test_a_missing_case_cannot_be_updated(client, auth, db):
    r = await put(client, auth("user-a"), case_file(), base_version=3)

    assert (r.status_code, r.json()) == (404, {"detail": "Case not found"})
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


@pytest.mark.parametrize("base_version", [0, 1])
async def test_another_user_cannot_read_or_change_a_file(client, auth, base_version):
    file = case_file()
    await put(client, auth("user-a"), file)

    read = await client.get(f"{URL}/{file['case_id']}", headers=auth("user-b"))
    write = await put(client, auth("user-b"), {**file, "title": "B's"}, base_version=base_version)

    for r in (read, write):
        assert (r.status_code, r.json()) == (404, {"detail": "Case not found"})
    saved = (await client.get(f"{URL}/{file['case_id']}", headers=auth("user-a"))).json()
    assert saved == {"version": 1, "case": file}


async def test_list_shows_only_the_callers_case_files(client, auth, case_of_a):
    first, second, other = case_file(title="First"), case_file(title="Second"), case_file()
    await put(client, auth("user-a"), first)
    await put(client, auth("user-a"), second)
    await put(client, auth("user-b"), other)

    r = await client.get(URL, headers=auth("user-a"))

    # case_of_a was made by the old route and has no file
    listed = r.json()["case_files"]
    assert [(c["case_id"], c["title"], c["version"]) for c in listed] == [
        (second["case_id"], "Second", 1), (first["case_id"], "First", 1),
    ]
    assert set(listed[0]) == {"case_id", "title", "version", "updated_at"}
    assert listed[0]["updated_at"].endswith(("Z", "+00:00"))


async def test_a_case_made_by_the_old_route_can_take_a_file(client, auth, case_of_a):
    r = await client.get(f"{URL}/{case_of_a}", headers=auth("user-a"))
    assert r.status_code == 404  # it has no file yet

    r = await put(client, auth("user-a"), case_file(case_of_a))

    assert r.json() == {"version": 1}


async def test_the_old_case_routes_show_it(client, auth):
    file = case_file()
    await put(client, auth("user-a"), file)

    r = await client.get(f"/api/v1/cases/{file['case_id']}", headers=auth("user-a"))

    shown = {key: r.json()[key] for key in ("name", "state_code", "hospital_type", "grievance_type")}
    assert shown == {
        "name": "Sample Hospital discharge", "state_code": "MH",
        "hospital_type": "private", "grievance_type": "discharge_held",
    }


async def test_a_file_with_only_the_required_fields_is_saved_as_sent(client, auth):
    file = {"case_id": str(uuid.uuid4()), "created_at": AT}

    assert (await put(client, auth("user-a"), file)).status_code == 200

    r = await client.get(f"{URL}/{file['case_id']}", headers=auth("user-a"))
    assert r.json()["case"] == file


async def test_attachments_work_on_a_case_made_this_way(client, auth, monkeypatch):
    async def url(*args):
        return "http://storage.test/upload"

    monkeypatch.setattr(storage_service, "generate_presigned_put", url)
    file = case_file()
    await put(client, auth("user-a"), file)

    r = await client.post(
        f"/api/v1/cases/{file['case_id']}/attachments/upload-url",
        json={"original_filename": "a.png", "file_type": "image/png", "file_size_bytes": 10},
        headers=auth("user-a"),
    )

    assert r.status_code == 200
    assert r.json()["upload_url"] == "http://storage.test/upload"


async def test_case_id_must_match_the_path(client, auth, db):
    r = await put(client, auth("user-a"), case_file(), case_id=str(uuid.uuid4()))

    assert r.status_code == 422
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


@pytest.mark.parametrize("case_id", ["not-a-uuid", "a" * 5000])
async def test_case_id_must_be_a_uuid(client, auth, db, case_id):
    r = await put(client, auth("user-a"), case_file(case_id))

    assert r.status_code == 422
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


@pytest.mark.parametrize("value", ["\x00", "\ud800", float("nan"), float("inf")])
async def test_what_the_database_cannot_hold_gets_422_and_is_not_logged(client, auth, db, caplog, value):
    caplog.set_level(logging.DEBUG)
    file = case_file(unknown=[{"Zebulon": value}])
    body = json.dumps({"base_version": 0, "case": file})  # escapes, so the client can send it

    r = await client.put(
        f"{URL}/{file['case_id']}", content=body,
        headers={**auth("user-a"), "Content-Type": "application/json"},
    )

    assert r.status_code == 422
    assert "Zebulon" not in r.text + caplog.text
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


async def test_422_leaves_out_what_was_submitted(client, auth):
    file = case_file()
    file["facts"]["hospital_type"] = "Zebulon"

    r = await put(client, auth("user-a"), file)

    assert r.status_code == 422
    assert "Zebulon" not in r.text


async def test_over_1_mb_gets_413(client, auth, db):
    r = await put(client, auth("user-a"), case_file(padding="x" * 1024 * 1024))

    assert (r.status_code, r.json()) == (413, {"detail": "too_large"})
    assert await db.scalar(select(func.count()).select_from(Case)) == 0


async def test_a_file_larger_than_the_agents_limit_is_saved(client, auth):
    r = await put(client, auth("user-a"), case_file(padding="x" * 500_000))

    assert r.status_code == 200


@pytest.mark.parametrize("method,path", [("GET", URL), ("GET", URL + "/x"), ("PUT", URL + "/x")])
async def test_sign_in_is_required(client, method, path):
    r = await client.request(method, path, json={})

    assert r.status_code == 401

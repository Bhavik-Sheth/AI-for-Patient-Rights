import logging

import pytest
from sqlalchemy import func, select

from app.database import engine
from app.models.db import CaseAttachment, ComplaintDraft, ComplaintTemplate
from app.models.db.pdf_export import PdfExport
from app.models.db.pdf_template import PdfTemplate
from app.services import pdf_service
from app.services.retrieval.retrieval_service import retrieval_service
from app.services.retrieval.router import RouterOutput, query_router
from app.services.storage_service import storage_service


def test_sql_is_not_logged():
    assert engine.echo is False and engine.sync_engine.hide_parameters is True


async def test_unknown_origin_gets_no_cors_header(client):
    r = await client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
async def test_configured_origin_is_allowed_without_credentials(client, origin):
    r = await client.get("/health", headers={"Origin": origin})
    assert r.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in r.headers


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://evil.example/x.png", "/etc/passwd"])
def test_export_cannot_read_files(url):
    with pytest.raises(ValueError):
        pdf_service.data_only_fetcher(url)


@pytest.fixture
def stored(monkeypatch):
    """Storage faked; returns what an export uploaded."""
    objects = []

    async def put_object(bucket, key, data, content_type):
        objects.append(key)

    async def presigned_get(bucket, key, expires):
        return "http://storage.test/export.pdf"

    monkeypatch.setattr(storage_service, "put_object", put_object)
    monkeypatch.setattr(storage_service, "generate_presigned_get", presigned_get)
    return objects


@pytest.fixture
def rendered(monkeypatch):
    """WeasyPrint faked; returns what it was given to render."""
    calls = []

    class FakeWeasyPrint:
        class HTML:
            def __init__(self, string, url_fetcher=None):
                calls.append((string, url_fetcher))

            def write_pdf(self):
                return b"%PDF-fake"

    monkeypatch.setattr(pdf_service, "weasyprint", FakeWeasyPrint)
    return calls


async def test_export_escapes_user_text(client, auth, stored, rendered):
    name = '<link rel=attachment href="file:///x">'
    r = await client.post("/api/v1/cases", json={"name": name}, headers=auth("user-a"))
    url = f"/api/v1/cases/{r.json()['case_id']}/export"

    r = await client.post(url, json={"include": {}}, headers=auth("user-a"))

    assert r.status_code == 200
    [(html, url_fetcher)] = rendered
    assert "<link rel=attachment" not in html
    assert "&lt;link rel=attachment" in html
    assert url_fetcher is pdf_service.data_only_fetcher


async def test_export_without_weasyprint_is_an_error(client, auth, db, case_of_a, stored, monkeypatch):
    monkeypatch.setattr(pdf_service, "weasyprint", None)

    r = await client.post(f"/api/v1/cases/{case_of_a}/export", json={"include": {}}, headers=auth("user-a"))

    assert r.status_code == 503
    assert stored == []
    assert await db.scalar(select(func.count()).select_from(PdfExport)) == 0


async def test_export_with_draft_ids_includes_only_this_cases_live_drafts(
    client, auth, db, case_of_a, stored, rendered
):
    r = await client.post("/api/v1/cases", json={"name": "B's case"}, headers=auth("user-b"))
    template = ComplaintTemplate(
        template_name="t", authority_name="a", grievance_type="billing", required_variables=[], template_body="b"
    )
    pdf_template = PdfTemplate(
        version_tag="test", content="{% for d in drafts %}[{{ d.rendered_letter }}]{% endfor %}", is_active=True
    )
    db.add_all([template, pdf_template])
    await db.flush()
    mine = ComplaintDraft(case_id=case_of_a, template_id=template.template_id, rendered_letter="mine")
    theirs = ComplaintDraft(case_id=r.json()["case_id"], template_id=template.template_id, rendered_letter="theirs")
    gone = ComplaintDraft(
        case_id=case_of_a, template_id=template.template_id, rendered_letter="gone", deleted=True
    )
    db.add_all([mine, theirs, gone])
    await db.commit()

    body = {"include": {"complaint_drafts": [mine.draft_id, theirs.draft_id, gone.draft_id]}}
    r = await client.post(f"/api/v1/cases/{case_of_a}/export", json=body, headers=auth("user-a"))

    assert r.status_code == 200
    assert rendered[0][0] == "[mine]"


async def test_attachment_read_failure_logs_no_filename(
    client, auth, db, case_of_a, stored, rendered, monkeypatch, caplog, capsys
):
    key = f"cases/{case_of_a}/attachments/x/ravi-kumar-scan.jpg"
    attachment = CaseAttachment(
        case_id=case_of_a, original_filename="ravi-kumar-scan.jpg", file_type="image/jpeg",
        file_size_bytes=1, storage_key=key, upload_confirmed=True,
    )
    db.add(attachment)
    await db.commit()

    async def broken(bucket, storage_key):
        raise ConnectionError(f"could not read {storage_key}")

    monkeypatch.setattr(storage_service, "get_object_bytes", broken)

    r = await client.post(f"/api/v1/cases/{case_of_a}/export", json={"include": {}}, headers=auth("user-a"))

    assert r.status_code == 200
    out = capsys.readouterr()
    everything = caplog.text + out.out + out.err
    assert "ravi-kumar" not in everything
    assert attachment.id in everything and "ConnectionError" in everything


async def test_router_reply_is_not_logged(db, monkeypatch, caplog):
    async def classify(*args, **kwargs):
        return RouterOutput(query_type="Ravi Kumar", topic_tags=["9876543210"])

    async def stop(*args, **kwargs):
        raise RuntimeError("stop after the router")

    monkeypatch.setattr(query_router, "classify", classify)
    monkeypatch.setattr("app.services.retrieval.retrieval_service.embedder.embed_query", stop)
    caplog.set_level(logging.DEBUG)

    await retrieval_service.retrieve_full(query="q", state_code="MH", db=db)

    assert "RuntimeError" in caplog.text  # the pipeline got past the router
    assert "stop after the router" not in caplog.text  # an error can repeat what the user typed
    assert "Ravi Kumar" not in caplog.text and "9876543210" not in caplog.text

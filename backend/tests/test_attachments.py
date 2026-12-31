from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.models.db import CaseAttachment
from app.services.storage_service import storage_service

MB = 1024 * 1024


@pytest.fixture
def storage(monkeypatch):
    """Stands in for MinIO. `size` is what the uploaded object weighs, None if nothing was uploaded."""
    fake = SimpleNamespace(size=100, deleted=[])

    async def generate_presigned_put(bucket, key, expires):
        return f"http://minio.test/{key}"

    async def object_size(bucket, key):
        return fake.size

    async def delete_object(bucket, key):
        fake.deleted.append(key)

    monkeypatch.setattr(storage_service, "generate_presigned_put", generate_presigned_put)
    monkeypatch.setattr(storage_service, "object_size", object_size)
    monkeypatch.setattr(storage_service, "delete_object", delete_object)
    return fake


@pytest.fixture
def api(client, auth, case_of_a):
    """Attachment calls of user-a on their own case."""
    base = f"/api/v1/cases/{case_of_a}/attachments"

    async def upload_url(filename="x.pdf", size=100):
        body = {"original_filename": filename, "file_type": "application/pdf", "file_size_bytes": size}
        return await client.post(f"{base}/upload-url", json=body, headers=auth("user-a"))

    async def confirm(attachment_id):
        body = {"attachment_id": attachment_id, "file_size_bytes": 100}
        return await client.post(f"{base}/confirm", json=body, headers=auth("user-a"))

    async def listed():
        return (await client.get(base, headers=auth("user-a"))).json()

    return SimpleNamespace(case=case_of_a, upload_url=upload_url, confirm=confirm, listed=listed)


@pytest.mark.parametrize("size", [-1_000_000_000, 0])
async def test_declared_size_must_be_positive(api, storage, db, size):
    # A negative pending row would lower the sum behind the case total
    assert (await api.upload_url(size=size)).status_code == 422
    assert await db.scalar(select(func.count()).select_from(CaseAttachment)) == 0


async def test_confirm_stores_the_real_size(api, storage):
    upload = (await api.upload_url()).json()
    storage.size = 5000
    r = await api.confirm(upload["attachment_id"])
    assert r.status_code == 200 and r.json()["file_size_bytes"] == 5000
    assert (await api.listed())["total_size_bytes"] == 5000
    assert storage.deleted == []


async def test_confirm_rejects_oversize_upload(api, storage, db):
    upload = (await api.upload_url()).json()
    storage.size = 10 * MB + 1
    r = await api.confirm(upload["attachment_id"])
    assert r.status_code == 413
    assert storage.deleted == [upload["storage_key"]]
    # The rejected row no longer counts towards the case total
    assert (await db.get(CaseAttachment, upload["attachment_id"])).deleted

    # Nor can it be brought back by uploading again to the same URL
    storage.size = 100
    assert (await api.confirm(upload["attachment_id"])).status_code == 404


async def test_confirm_accepts_a_file_at_the_limit(api, storage):
    upload = (await api.upload_url()).json()
    storage.size = 10 * MB
    assert (await api.confirm(upload["attachment_id"])).status_code == 200


async def test_confirm_rejects_upload_over_the_case_total(api, storage, db):
    db.add_all(
        CaseAttachment(
            case_id=api.case, original_filename="a.pdf", file_type="application/pdf",
            file_size_bytes=9 * MB, storage_key=f"k{i}", upload_confirmed=True,
        )
        for i in range(5)
    )
    await db.commit()
    upload = (await api.upload_url()).json()
    storage.size = 5 * MB + 1
    r = await api.confirm(upload["attachment_id"])
    assert r.status_code == 413 and r.json()["detail"] == "Case exceeds 50MB total limit"
    assert storage.deleted == [upload["storage_key"]]


async def test_confirm_without_an_upload(api, storage):
    upload = (await api.upload_url()).json()
    storage.size = None
    assert (await api.confirm(upload["attachment_id"])).status_code == 400


@pytest.mark.parametrize("filename", ["../../other/x.pdf", "..\\..\\other\\x.pdf", "/x.pdf"])
async def test_filename_cannot_leave_the_case_folder(api, storage, db, filename):
    r = await api.upload_url(filename)
    attachment_id = r.json()["attachment_id"]
    assert r.json()["storage_key"] == f"cases/{api.case}/attachments/{attachment_id}/x.pdf"
    assert (await db.get(CaseAttachment, attachment_id)).original_filename == "x.pdf"


@pytest.mark.parametrize("filename", ["", "..", "a/..", "a/", "."])
async def test_filename_without_a_name_is_rejected(api, storage, filename):
    assert (await api.upload_url(filename)).status_code == 422

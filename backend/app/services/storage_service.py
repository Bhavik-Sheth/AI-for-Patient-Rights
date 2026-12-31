from minio import Minio
from minio.error import S3Error
import asyncio
import io
from app.config import settings
from datetime import timedelta

class StorageService:
    def __init__(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_USE_SSL
        )
        
    async def ensure_buckets(self):
        def _ensure():
            for bucket in [settings.MINIO_ATTACHMENTS_BUCKET, settings.MINIO_EXPORTS_BUCKET]:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
        await asyncio.to_thread(_ensure)

    async def generate_presigned_put(self, bucket: str, key: str, expires: int) -> str:
        def _generate():
            return self.client.presigned_put_object(bucket, key, expires=timedelta(seconds=expires))
        return await asyncio.to_thread(_generate)

    async def generate_presigned_get(self, bucket: str, key: str, expires: int) -> str:
        def _generate():
            return self.client.presigned_get_object(bucket, key, expires=timedelta(seconds=expires))
        return await asyncio.to_thread(_generate)

    async def object_size(self, bucket: str, key: str) -> int | None:
        """Size of the stored object in bytes, or None if there is none."""
        def _stat():
            try:
                return self.client.stat_object(bucket, key).size
            except S3Error:
                return None
        return await asyncio.to_thread(_stat)

    async def get_object_bytes(self, bucket: str, key: str) -> bytes:
        def _get():
            response = self.client.get_object(bucket, key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()
        return await asyncio.to_thread(_get)

    async def put_object(self, bucket: str, key: str, data: bytes, content_type: str) -> None:
        def _put():
            self.client.put_object(bucket, key, io.BytesIO(data), len(data), content_type=content_type)
        await asyncio.to_thread(_put)

    async def delete_object(self, bucket: str, key: str) -> None:
        def _delete():
            self.client.remove_object(bucket, key)
        await asyncio.to_thread(_delete)

storage_service = StorageService()
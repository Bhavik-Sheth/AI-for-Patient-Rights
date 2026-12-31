import os
import subprocess
import sys
import time

# Must be set before anything from `app` is imported: settings and engine are built at import time.
# TEST_DB_NAME lets parallel runs use separate databases.
TEST_DB = os.environ.get("TEST_DB_NAME") or "nyayaswasth_test"
# This database gets dropped, so refuse anything not named as a test database
assert "test" in TEST_DB, f"TEST_DB_NAME must contain 'test', got {TEST_DB!r}"
os.environ["POSTGRES_DB"] = TEST_DB
SUPABASE_URL = "https://test.supabase.co"
os.environ["SUPABASE_URL"] = SUPABASE_URL

import asyncpg
import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import text

from app.config import settings
from app.database import AsyncSessionLocal, engine
from app.main import app
from app.models.db import Base

SIGNING_KEY = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(scope="session")
async def test_database():
    """Recreate the test database and build its schema with the migrations."""
    conn = await asyncpg.connect(
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        database="postgres",
    )
    try:
        await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        # template0 avoids failing on a collation version mismatch in template1
        await conn.execute(f"CREATE DATABASE {TEST_DB} TEMPLATE template0")
    finally:
        await conn.close()

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_tables(test_database):
    # Never truncate anything but the test database
    assert engine.url.database == TEST_DB
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def db():
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def local_signing_key(monkeypatch):
    """Verify against the test key instead of fetching Supabase's JWKS."""
    monkeypatch.setattr("app.dependencies.signing_key", lambda token: SIGNING_KEY.public_key())


@pytest.fixture
def make_token():
    def make(sub: str, /, **claim_overrides) -> str:
        claims = {
            "sub": sub,
            "aud": "authenticated",
            "iss": f"{SUPABASE_URL}/auth/v1",
            "role": "authenticated",
            "exp": int(time.time()) + 3600,
            **claim_overrides,
        }
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, SIGNING_KEY, algorithm="ES256")

    return make


@pytest.fixture
def auth(make_token):
    def headers(sub: str) -> dict:
        return {"Authorization": f"Bearer {make_token(sub)}"}

    return headers

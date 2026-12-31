import os
import re
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def check_test_db_name(name):
    """The name goes unquoted into DROP DATABASE, so allow only a plain identifier marked as a test database."""
    if not re.fullmatch(r"[a-z0-9_]+", name) or "test" not in name.split("_"):
        raise RuntimeError(
            f"TEST_DB_NAME must use only a-z, 0-9 and _, with 'test' as a whole word, got {name!r}"
        )
    return name


# Must be set before anything from `app` is imported: settings and engine are built at import time.
# TEST_DB_NAME lets parallel runs use separate databases.
TEST_DB = check_test_db_name(os.environ.get("TEST_DB_NAME") or "nyayaswasth_test")
os.environ["POSTGRES_DB"] = TEST_DB

import asyncpg
import httpx
import pytest
from sqlalchemy import text

from app.config import settings
from app.database import AsyncSessionLocal, engine
from app.main import app
from app.models.db import Base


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
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR, capture_output=True, text=True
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

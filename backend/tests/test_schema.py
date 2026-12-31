import subprocess
import sys

from conftest import BACKEND_DIR


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}


def test_models_match_migrations():
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "check"], cwd=BACKEND_DIR, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr

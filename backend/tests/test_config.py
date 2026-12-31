import os
import subprocess
import sys

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.models.schemas.draft import DraftCreateRequest, DraftUpdateRequest
from app.models.schemas.query import QueryRequest
from conftest import BACKEND_DIR

PASSWORD = "made%up@pass/w:rd#1"


def _run(*args):
    return subprocess.run(
        [sys.executable, *args], cwd=BACKEND_DIR, capture_output=True, text=True,
        env={**os.environ, "POSTGRES_PASSWORD": PASSWORD},
    )


def test_engine_accepts_a_password_with_special_characters():
    code = (
        "import os; from app.database import engine; "
        "_, args = engine.dialect.create_connect_args(engine.url); "
        "assert args['password'] == os.environ['POSTGRES_PASSWORD'] and args['host'] == 'localhost'"
    )
    result = _run("-c", code)
    assert result.returncode == 0, result.stderr


def test_migrations_accept_a_password_with_special_characters():
    # It is not the real password, so getting as far as the server's refusal means it was passed on
    result = _run("-m", "alembic", "current")
    output = result.stdout + result.stderr
    assert "password authentication failed" in output
    assert PASSWORD not in output


def test_supabase_url_trailing_slash_is_dropped():
    assert Settings(SUPABASE_URL="https://x.supabase.co/").SUPABASE_URL == "https://x.supabase.co"


@pytest.mark.parametrize("field", [
    {"query": "x" * 4001}, {"state_code": "x" * 51},
    {"user_context": {"hospital_type": "x" * 201}}, {"user_context": {"incident_date": "x" * 201}},
])
def test_long_query_fields_are_rejected(field):
    with pytest.raises(ValidationError):
        QueryRequest(**{"query": "x" * 4000, "state_code": "MH", **field})


@pytest.mark.parametrize("variables", [
    {"facts": "x" * 4001}, {"facts": ["x" * 4001]}, {"patient_name": "x" * 201},
    {f"v{i}": "x" for i in range(101)},
])
def test_long_draft_variables_are_rejected(variables):
    with pytest.raises(ValidationError):
        DraftCreateRequest(template_id="t", case_id="c", variables=variables)
    with pytest.raises(ValidationError):
        DraftUpdateRequest(variables=variables)


def test_ordinary_draft_variables_are_accepted():
    variables = {"facts": "x" * 4000, "patient_name": "Asha Rao", "amount": 5000, "note": None}
    assert DraftUpdateRequest(variables=variables).variables == variables

import json

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from sqlalchemy import func, select

from app.config import settings
# Bound at import, so this is the real function, not the one the autouse fixture installs
from app.dependencies import signing_key
from app.models.db import UserProfile

ME = "/api/v1/users/me"


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def claims_of(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})


async def test_valid_token(client, auth):
    r = await client.get(ME, headers=auth("user-a"))
    assert r.status_code == 200 and r.json()["user_id"] == "user-a"


@pytest.mark.parametrize("overrides", [
    {"exp": 0}, {"aud": "anon"}, {"iss": "https://evil.example/auth/v1"},
    {"role": "anon"}, {"is_anonymous": True}, {"sub": None},
    {"exp": None}, {"aud": None}, {"iss": None}, {"role": None}, {"sub": ""},
])
async def test_bad_claims_rejected(client, make_token, overrides):
    r = await client.get(ME, headers=bearer(make_token("user-a", **overrides)))
    assert r.status_code == 401


async def test_other_key_rejected(client, make_token):
    claims = claims_of(make_token("user-a"))
    forged = jwt.encode(claims, ec.generate_private_key(ec.SECP256R1()), algorithm="ES256")
    r = await client.get(ME, headers=bearer(forged))
    assert r.status_code == 401


async def test_hs256_and_unsigned_rejected(client, make_token):
    claims = claims_of(make_token("user-a"))
    for token in (jwt.encode(claims, "x" * 32, "HS256"), jwt.encode(claims, None, "none")):
        r = await client.get(ME, headers=bearer(token))
        assert r.status_code == 401


async def test_algorithm_not_matching_the_key_rejected(client, make_token):
    # The header says RS256 but the key looked up for it is an EC key
    claims = claims_of(make_token("user-a"))
    token = jwt.encode(claims, rsa.generate_private_key(65537, 2048), algorithm="RS256")
    r = await client.get(ME, headers=bearer(token))
    assert r.status_code == 401


async def test_error_detail_does_not_repeat_the_exception(client, make_token, monkeypatch):
    def fail(token):
        raise jwt.PyJWKClientConnectionError("internal detail")

    monkeypatch.setattr("app.dependencies.signing_key", fail)
    r = await client.get(ME, headers=bearer(make_token("user-a")))
    assert r.status_code == 401 and r.json() == {"detail": "Invalid token"}


async def test_empty_supabase_url_rejects_every_token(client, make_token, monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "")
    for token in (make_token("user-a"), make_token("user-a", iss="/auth/v1")):
        r = await client.get(ME, headers=bearer(token))
        assert r.status_code == 401


async def test_first_call_of_a_new_user_can_create_a_case(client, auth):
    r = await client.post("/api/v1/cases", json={"name": "n", "state_code": "MH"}, headers=auth("new-user"))
    assert r.status_code == 200


async def test_repeat_calls_keep_one_profile(client, auth, db):
    for _ in range(2):
        r = await client.post("/api/v1/cases", json={"name": "n"}, headers=auth("user-a"))
        assert r.status_code == 200
    assert await db.scalar(select(func.count()).select_from(UserProfile)) == 1


async def test_rejected_token_creates_no_profile(client, make_token, db):
    await client.get(ME, headers=bearer(make_token("user-a", role="anon")))
    assert await db.scalar(select(func.count()).select_from(UserProfile)) == 0


def test_signing_key_reads_the_project_jwks(monkeypatch):
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key()))
    fetched = []

    def fetch_data(self):
        fetched.append(self.uri)
        return {"keys": [{**jwk, "kid": "k1", "use": "sig", "alg": "ES256"}]}

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch_data)
    token = jwt.encode({"sub": "user-a"}, private_key, algorithm="ES256", headers={"kid": "k1"})

    key = signing_key(token)

    assert key.public_numbers() == private_key.public_key().public_numbers()
    assert fetched == [f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"]

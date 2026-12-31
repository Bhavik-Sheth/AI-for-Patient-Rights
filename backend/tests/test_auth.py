import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from sqlalchemy import func, select

from app.config import settings
# Bound at import, so this is the real function, not the one the autouse fixture installs
from app.dependencies import _jwks_client, signing_key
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


class FakeJWKS:
    """Stands in for the JWKS endpoint and the clock, so nothing touches the network."""

    def __init__(self):
        self.now = 1000.0
        self.keys = {"k1": ec.generate_private_key(ec.SECP256R1())}
        self.fetched = []
        self.down = False
        self.delay = 0

    def fetch_data(self, client):
        self.fetched.append((client.uri, client.timeout))
        time.sleep(self.delay)
        if self.down:
            raise jwt.PyJWKClientConnectionError("down")
        return {"keys": [
            {**json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key())), "kid": kid, "use": "sig"}
            for kid, key in self.keys.items()
        ]}

    def lookup(self, kid):
        """Ask signing_key for the key of a token that names this kid."""
        signer = self.keys.get(kid) or ec.generate_private_key(ec.SECP256R1())
        headers = {"kid": kid} if kid else {}
        return signing_key(jwt.encode({"sub": "user-a"}, signer, "ES256", headers=headers))

    def is_key(self, key, kid):
        return key.public_numbers() == self.keys[kid].public_key().public_numbers()


@pytest.fixture
def jwks(monkeypatch):
    fake = FakeJWKS()
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda client: fake.fetch_data(client))
    monkeypatch.setattr("app.dependencies.time", SimpleNamespace(monotonic=lambda: fake.now))
    _jwks_client.cache_clear()
    yield fake
    _jwks_client.cache_clear()


def test_signing_key_reads_the_project_jwks(jwks):
    assert jwks.is_key(jwks.lookup("k1"), "k1")
    assert jwks.fetched == [("https://test.supabase.co/auth/v1/.well-known/jwks.json", 5)]


def test_unknown_kids_fetch_once_per_cooldown(jwks):
    for kid in ("x", "y", None, "x"):
        with pytest.raises(jwt.PyJWKClientError):
            jwks.lookup(kid)
    assert len(jwks.fetched) == 1

    jwks.now += 30
    with pytest.raises(jwt.PyJWKClientError):
        jwks.lookup("x")
    assert len(jwks.fetched) == 2


def test_failed_fetch_keeps_the_previous_keys(jwks):
    jwks.lookup("k1")
    jwks.down = True

    # An unknown kid triggers a fetch that fails
    jwks.now += 30
    with pytest.raises(jwt.PyJWKClientError):
        jwks.lookup("x")
    assert jwks.is_key(jwks.lookup("k1"), "k1")

    # So does the periodic refresh once the key set is old
    jwks.now += 300
    assert jwks.is_key(jwks.lookup("k1"), "k1")
    assert jwks.is_key(jwks.lookup("k1"), "k1")
    assert len(jwks.fetched) == 3


def test_failed_first_fetch_is_not_retried_within_the_cooldown(jwks):
    jwks.down = True
    for _ in range(3):
        with pytest.raises(jwt.PyJWKClientError):
            jwks.lookup("k1")
    assert len(jwks.fetched) == 1

    jwks.down = False
    jwks.now += 30
    assert jwks.is_key(jwks.lookup("k1"), "k1")


def test_rotated_keys_are_picked_up(jwks):
    jwks.lookup("k1")
    jwks.keys = {"k2": ec.generate_private_key(ec.SECP256R1())}

    jwks.now += 30
    assert jwks.is_key(jwks.lookup("k2"), "k2")
    # The withdrawn key is gone with the old set
    with pytest.raises(jwt.PyJWKClientError):
        jwks.lookup("k1")


def test_removed_key_stops_working_when_the_set_expires(jwks):
    jwks.lookup("k1")
    jwks.keys = {"k2": ec.generate_private_key(ec.SECP256R1())}

    jwks.now += 300
    with pytest.raises(jwt.PyJWKClientError):
        jwks.lookup("k1")


def test_concurrent_first_requests_share_one_fetch(jwks):
    jwks.delay = 0.2
    with ThreadPoolExecutor(8) as pool:
        keys = list(pool.map(jwks.lookup, ["k1"] * 8))
    assert all(jwks.is_key(key, "k1") for key in keys)
    assert len(jwks.fetched) == 1

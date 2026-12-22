import hashlib
import json
import os
import secrets
import struct

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url

from server.server import create_app

ORIGIN = "http://testserver"
RP_ID = "testserver"


class SoftAuthenticator:
    """A minimal platform authenticator: P-256 key, 'none' attestation,
    user presence and verification always set."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = secrets.token_bytes(16)
        self.sign_count = 0

    def _client_data(self, kind, options, origin):
        return json.dumps(
            {"type": kind, "challenge": options["challenge"], "origin": origin}
        ).encode()

    def _cose_key(self):
        numbers = self.key.public_key().public_numbers()
        return cbor2.dumps({
            1: 2, 3: -7, -1: 1,
            -2: numbers.x.to_bytes(32, "big"),
            -3: numbers.y.to_bytes(32, "big"),
        })

    def create(self, options, origin=ORIGIN):
        rp_hash = hashlib.sha256(options["rp"]["id"].encode()).digest()
        auth_data = (
            rp_hash + bytes([0x01 | 0x04 | 0x40]) + struct.pack(">I", 0)
            + b"\0" * 16 + struct.pack(">H", len(self.credential_id))
            + self.credential_id + self._cose_key()
        )
        attestation = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
        cid = bytes_to_base64url(self.credential_id)
        return {
            "id": cid, "rawId": cid, "type": "public-key",
            "response": {
                "clientDataJSON": bytes_to_base64url(self._client_data("webauthn.create", options, origin)),
                "attestationObject": bytes_to_base64url(attestation),
            },
        }

    def get(self, options, origin=ORIGIN):
        self.sign_count += 1
        rp_hash = hashlib.sha256(options["rpId"].encode()).digest()
        auth_data = rp_hash + bytes([0x01 | 0x04]) + struct.pack(">I", self.sign_count)
        client_data = self._client_data("webauthn.get", options, origin)
        signature = self.key.sign(
            auth_data + hashlib.sha256(client_data).digest(), ec.ECDSA(hashes.SHA256())
        )
        cid = bytes_to_base64url(self.credential_id)
        return {
            "id": cid, "rawId": cid, "type": "public-key",
            "response": {
                "clientDataJSON": bytes_to_base64url(client_data),
                "authenticatorData": bytes_to_base64url(auth_data),
                "signature": bytes_to_base64url(signature),
            },
        }


@pytest.fixture
def client(tmp_path):
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:////" + (tmp_path / "t.db").as_posix().lstrip("/")
    with TestClient(create_app()) as c:
        token = c.post("/api/setup", json={"username": "admin", "password": "admin"}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


def register(client, authenticator, password="admin", name="laptop"):
    res = client.post("/api/passkeys/register/options", json={"currentPassword": password})
    assert res.status_code == 200, res.text
    body = res.json()
    return client.post("/api/passkeys/register", json={
        "challengeId": body["challengeId"],
        "credential": authenticator.create(body["options"]),
        "name": name,
    })


def passkey_login(client, authenticator, origin=ORIGIN):
    body = client.post("/api/passkeys/login/options").json()
    return client.post("/api/passkeys/login", json={
        "challengeId": body["challengeId"],
        "credential": authenticator.get(body["options"], origin),
    })


def test_register_then_sign_in_without_password(client):
    auth = SoftAuthenticator()
    assert register(client, auth).json()["ok"] is True
    listed = client.get("/api/passkeys").json()
    assert [p["name"] for p in listed] == ["laptop"] and listed[0]["last_used_at"] is None

    session_token = client.headers.pop("Authorization")
    res = passkey_login(client, auth)
    assert res.status_code == 200, res.text
    client.headers["Authorization"] = f"Bearer {res.json()['token']}"
    assert client.get("/api/passkeys").json()[0]["last_used_at"] is not None
    assert session_token


def test_registration_needs_the_current_password(client):
    res = client.post("/api/passkeys/register/options", json={"currentPassword": "wrong"})
    assert res.status_code == 403


def test_challenge_is_single_use(client):
    auth = SoftAuthenticator()
    register(client, auth)
    client.headers.pop("Authorization")
    body = client.post("/api/passkeys/login/options").json()
    payload = {"challengeId": body["challengeId"], "credential": auth.get(body["options"])}
    assert client.post("/api/passkeys/login", json=payload).status_code == 200
    replay = client.post("/api/passkeys/login", json=payload)
    assert replay.status_code == 400 and replay.json()["detail"] == "passkeyChallengeExpired"


def test_rejects_other_origin_unknown_key_and_inactive_user(client):
    auth = SoftAuthenticator()
    register(client, auth)
    admin_auth = client.headers.pop("Authorization")

    assert passkey_login(client, auth, origin="https://evil.example").status_code == 401
    assert passkey_login(client, SoftAuthenticator()).status_code == 401

    client.headers["Authorization"] = admin_auth
    other = SoftAuthenticator()
    client.post("/api/users", json={"username": "bob", "password": "bobpass", "is_admin": False})
    bob = client.post("/api/login", json={"username": "bob", "password": "bobpass"}).json()["token"]
    client.headers["Authorization"] = f"Bearer {bob}"
    assert register(client, other, password="bobpass").status_code == 200
    client.headers["Authorization"] = admin_auth
    bob_id = next(u["id"] for u in client.get("/api/users").json() if u["username"] == "bob")
    assert client.post(f"/api/users/{bob_id}/deactivate", json={"adminPassword": "admin"}).status_code == 200
    client.headers.pop("Authorization")
    assert passkey_login(client, other).status_code == 401


def test_delete_is_scoped_to_owner_and_user_delete_cleans_up(client):
    auth = SoftAuthenticator()
    register(client, auth)
    pid = client.get("/api/passkeys").json()[0]["id"]
    admin_auth = client.headers["Authorization"]

    client.post("/api/users", json={"username": "eve", "password": "evepass", "is_admin": False})
    eve = client.post("/api/login", json={"username": "eve", "password": "evepass"}).json()["token"]
    client.headers["Authorization"] = f"Bearer {eve}"
    assert client.delete(f"/api/passkeys/{pid}").status_code == 404
    eve_auth = SoftAuthenticator()
    register(client, eve_auth, password="evepass")

    client.headers["Authorization"] = admin_auth
    assert client.delete(f"/api/passkeys/{pid}").status_code == 200
    assert client.get("/api/passkeys").json() == []

    eve_id = next(u["id"] for u in client.get("/api/users").json() if u["username"] == "eve")
    assert client.request("DELETE", f"/api/users/{eve_id}", json={"adminPassword": "admin"}).status_code == 200
    client.headers.pop("Authorization")
    assert passkey_login(client, eve_auth).status_code == 401


def test_api_keys_cannot_manage_passkeys(client):
    key = client.post("/api/api-keys", json={"name": "k", "role": "readwrite"}).json()["key"]
    client.headers.pop("Authorization")
    assert client.get("/api/passkeys", headers={"X-API-Key": key}).status_code == 401
    assert client.post(
        "/api/passkeys/register/options", headers={"X-API-Key": key}, json={"currentPassword": "admin"}
    ).status_code == 401


def test_base_url_setting_sets_the_relying_party(client):
    client.post("/api/settings", json={"settings": {"primaryBaseURL": "https://status.example.com"}})
    options = client.post("/api/passkeys/register/options", json={"currentPassword": "admin"}).json()["options"]
    assert options["rp"]["id"] == "status.example.com"
    assert base64url_to_bytes(options["challenge"])

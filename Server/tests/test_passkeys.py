"""Passkeys, checked with a small software authenticator: an ES256 key that answers like a phone or a laptop would."""
import base64
import hashlib
import json
import os

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from app import auth, passkeys
from app.service import Service
from app.storage import SqliteStorage

ORIGIN = "https://starfall.example"


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class SoftKey:
    def __init__(self, rp_id="starfall.example"):
        self.rp_id, self.key, self.id, self.count = rp_id, ec.generate_private_key(ec.SECP256R1()), os.urandom(16), 0
        self.user_handle = None

    def _client(self, kind, challenge, origin):
        return json.dumps({"type": kind, "challenge": challenge, "origin": origin}).encode()

    def create(self, options, origin=ORIGIN):
        self.user_handle = options["user"]["id"]
        n = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})
        auth_data = (hashlib.sha256(self.rp_id.encode()).digest() + bytes([0x45]) + self.count.to_bytes(4, "big")
                     + bytes(16) + len(self.id).to_bytes(2, "big") + self.id + cose)
        att = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key",
                "response": {"clientDataJSON": b64(self._client("webauthn.create", options["challenge"], origin)),
                             "attestationObject": b64(att)}}

    def get(self, options, origin=ORIGIN):
        self.count += 1
        auth_data = hashlib.sha256(self.rp_id.encode()).digest() + bytes([0x05]) + self.count.to_bytes(4, "big")
        cd = self._client("webauthn.get", options["challenge"], origin)
        sig = self.key.sign(auth_data + hashlib.sha256(cd).digest(), ec.ECDSA(hashes.SHA256()))
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key",
                "response": {"clientDataJSON": b64(cd), "authenticatorData": b64(auth_data), "signature": b64(sig),
                             "userHandle": self.user_handle}}


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    s.signup("ann", "ann@x.org", "password123")
    return s


def add(svc, u, key, name="My phone"):
    out = svc.passkey_add_begin(u, ORIGIN)[1]
    assert out["ok"], out
    return svc.passkey_add_finish(u, out["id"], key.create(out["options"]), name)[1]


def signin(svc, key, origin=ORIGIN):
    out = svc.passkey_signin_begin(origin)[1]
    return svc.passkey_signin_finish(out["id"], key.get(out["options"], origin))[1]


def test_add_a_passkey_and_sign_in_with_it(svc):
    ann, key = svc.store.get_user("ann"), SoftKey()
    out = add(svc, ann, key)
    assert out["ok"] and [k["name"] for k in out["passkeys"]] == ["My phone"]
    res = signin(svc, key)
    assert res["ok"] and svc.session_user(res["token"])["name"] == "ann" and res["user"]["passkeys"] == 1
    assert svc.store.get_user("ann")["passkeys"][0]["sign_count"] == 1 and svc.signin("ann", "password123", False)[1]["ok"]


def test_several_passkeys_each_removable(svc):
    ann, k1, k2 = svc.store.get_user("ann"), SoftKey(), SoftKey()
    add(svc, ann, k1, "phone")
    out = add(svc, svc.store.get_user("ann"), k2, "laptop")
    assert [k["name"] for k in out["passkeys"]] == ["phone", "laptop"]
    gone = svc.passkey_delete(svc.store.get_user("ann"), out["passkeys"][0]["id"])[1]
    assert [k["name"] for k in gone["passkeys"]] == ["laptop"]
    assert not signin(svc, k1)["ok"] and signin(svc, k2)["ok"]


def test_a_challenge_is_used_once_and_must_match(svc):
    ann, key = svc.store.get_user("ann"), SoftKey()
    add(svc, ann, key)
    out = svc.passkey_signin_begin(ORIGIN)[1]
    answer = key.get(out["options"])
    assert svc.passkey_signin_finish(out["id"], answer)[1]["ok"]
    assert not svc.passkey_signin_finish(out["id"], answer)[1]["ok"]                  # replay
    other = svc.passkey_signin_begin(ORIGIN)[1]
    assert not svc.passkey_signin_finish(other["id"], answer)[1]["ok"]                 # old answer, new challenge


def test_a_passkey_made_for_another_site_or_page_is_refused(svc):
    ann = svc.store.get_user("ann")
    out = svc.passkey_add_begin(ann, ORIGIN)[1]
    assert not svc.passkey_add_finish(ann, out["id"], SoftKey("evil.example").create(out["options"]), "x")[1]["ok"]
    key = SoftKey()
    add(svc, ann, key)
    assert not signin(svc, key, origin="https://evil.example")["ok"]


def test_addresses_passkeys_work_at(svc):
    assert passkeys.relying_party("https://myhost.local:8200") == ("myhost.local", None)
    assert passkeys.relying_party("http://localhost:8111") == ("localhost", None)
    assert passkeys.relying_party("https://192.168.1.5:8200")[1].startswith("passkeys need the server's name")
    assert "https" in passkeys.relying_party("http://myhost.local:8200")[1]


def test_a_disabled_user_cannot_sign_in_with_a_passkey(svc):
    ann, key = svc.store.get_user("ann"), SoftKey()
    add(svc, ann, key)
    u = svc.store.get_user("ann")
    u["disabled"] = True
    svc.store.put_user(u)
    assert not signin(svc, key)["ok"]

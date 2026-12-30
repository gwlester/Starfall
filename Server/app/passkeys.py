"""Passkeys on the local server (ToDo 3; on AWS Cognito does this instead).

A player adds passkeys on the Account page (several, each named, each removable) and may then sign in with one
instead of the password, which stays. Uses the `webauthn` library (it brings `cryptography` and `cbor2`); without
it, passkeys are simply not offered.

A passkey belongs to one web address (the "relying party", here the host name the browser used): it works at
`https://<host name>` and at `http://localhost`, never at a bare IP address (browsers refuse). Challenges are kept
in memory for CHALLENGE_SECONDS; each is used once.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import secrets
import time
from urllib.parse import urlparse

CHALLENGE_SECONDS = 300
MAX_PASSKEYS = 10
NAME_MAX = 40
RP_NAME = "Sun Barons"


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def available() -> bool:
    try:
        import webauthn  # noqa: F401
        return True
    except ImportError:
        return False


def relying_party(origin: str | None) -> tuple[str | None, str | None]:
    """(rp_id, error) for the page's origin (the browser's Origin header)."""
    if not origin:
        return None, "no origin"
    u = urlparse(origin)
    host = u.hostname or ""
    try:
        ipaddress.ip_address(host)
        return None, "passkeys need the server's name in the address (like https://myhost.local:8200), not an IP address"
    except ValueError:
        pass
    if u.scheme != "https" and host != "localhost":
        return None, "passkeys need a secure (https) address"
    return host, None


def public_passkeys(u: dict) -> list[dict]:
    return [{"id": k["id"], "name": k["name"], "created": k["created"], "last_used": k.get("last_used")}
            for k in u.get("passkeys", [])]


class Passkeys:
    def _challenges(self) -> dict:
        if not hasattr(self, "_pk_challenges"):
            self._pk_challenges: dict[str, dict] = {}
        now = time.time()
        for k in [k for k, v in self._pk_challenges.items() if v["expires"] < now]:
            del self._pk_challenges[k]
        return self._pk_challenges

    def _take_challenge(self, cid: str, purpose: str, user: str | None = None) -> dict | None:
        c = self._challenges().pop(str(cid or ""), None)
        if not c or c["purpose"] != purpose or c.get("user") != user:
            return None
        return c

    def passkeys_list(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        return 200, {"available": available(), "passkeys": public_passkeys(u)}

    def passkey_add_begin(self, u, origin: str | None):
        """Options for navigator.credentials.create, for a new passkey of the signed-in user."""
        if not u:
            return 401, {"error": "sign in first"}
        if not available():
            return 200, {"ok": False, "errors": ["passkeys are not installed on this server (pip install webauthn)"]}
        rp_id, err = relying_party(origin)
        if err:
            return 200, {"ok": False, "errors": [err]}
        if len(u.get("passkeys", [])) >= MAX_PASSKEYS:
            return 200, {"ok": False, "errors": [f"at most {MAX_PASSKEYS} passkeys"]}
        import webauthn
        from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                              ResidentKeyRequirement, UserVerificationRequirement)
        if not u.get("webauthn_id"):
            u["webauthn_id"] = _b64(secrets.token_bytes(16))
            self.store.put_user(u)
        opts = webauthn.generate_registration_options(
            rp_id=rp_id, rp_name=RP_NAME, user_name=u["name"], user_id=_unb64(u["webauthn_id"]),
            user_display_name=u.get("display") or u["name"],
            exclude_credentials=[PublicKeyCredentialDescriptor(id=_unb64(k["id"])) for k in u.get("passkeys", [])],
            authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED,
                                                                   user_verification=UserVerificationRequirement.PREFERRED))
        cid = secrets.token_urlsafe(12)
        self._challenges()[cid] = {"challenge": opts.challenge, "purpose": "add", "user": u["name"], "rp_id": rp_id,
                                   "origin": origin, "expires": time.time() + CHALLENGE_SECONDS}
        return 200, {"ok": True, "id": cid, "options": json.loads(webauthn.options_to_json(opts))}

    def passkey_add_finish(self, u, cid: str, credential: dict, name: str):
        if not u:
            return 401, {"error": "sign in first"}
        name = " ".join(str(name or "").split())[:NAME_MAX] or "Passkey"
        c = self._take_challenge(cid, "add", u["name"])
        if not c:
            return 200, {"ok": False, "errors": ["that took too long; try again"]}
        import webauthn
        try:
            v = webauthn.verify_registration_response(credential=credential, expected_challenge=c["challenge"],
                                                      expected_rp_id=c["rp_id"], expected_origin=c["origin"])
        except Exception as e:                      # the library raises its own errors for every kind of bad answer
            self.log("passkey_add_failed", "warning", user=u["name"], error=str(e)[:200])
            return 200, {"ok": False, "errors": ["the passkey could not be checked"]}
        kid = _b64(v.credential_id)
        if self.find_passkey(kid):
            return 200, {"ok": False, "errors": ["that passkey is already in use"]}
        u = self.store.get_user(u["name"])
        u.setdefault("passkeys", []).append({"id": kid, "key": _b64(v.credential_public_key), "sign_count": v.sign_count,
                                             "name": name, "rp_id": c["rp_id"], "created": time.time(), "last_used": None})
        self.store.put_user(u)
        self.log("passkey_added", user=u["name"], name=name)
        return 200, {"ok": True, "passkeys": public_passkeys(u)}

    def passkey_delete(self, u, kid: str):
        if not u:
            return 401, {"error": "sign in first"}
        keys = u.get("passkeys", [])
        left = [k for k in keys if k["id"] != kid]
        if len(left) == len(keys):
            return 200, {"ok": False, "errors": ["no such passkey"]}
        u["passkeys"] = left
        self.store.put_user(u)
        self.log("passkey_removed", user=u["name"])
        return 200, {"ok": True, "passkeys": public_passkeys(u)}

    def find_passkey(self, kid: str) -> tuple[dict, dict] | None:
        """(user, passkey) for a credential id. Scans the users: fine for a local server."""
        for u in self.store.list_users():
            for k in u.get("passkeys", []):
                if k["id"] == kid:
                    return u, k
        return None

    def passkey_signin_begin(self, origin: str | None):
        """Options for navigator.credentials.get: any of this site's passkeys (the browser offers them)."""
        if not available():
            return 200, {"ok": False, "errors": ["passkeys are not installed on this server"]}
        rp_id, err = relying_party(origin)
        if err:
            return 200, {"ok": False, "errors": [err]}
        import webauthn
        opts = webauthn.generate_authentication_options(rp_id=rp_id)
        cid = secrets.token_urlsafe(12)
        self._challenges()[cid] = {"challenge": opts.challenge, "purpose": "signin", "user": None, "rp_id": rp_id,
                                   "origin": origin, "expires": time.time() + CHALLENGE_SECONDS}
        return 200, {"ok": True, "id": cid, "options": json.loads(webauthn.options_to_json(opts))}

    def passkey_signin_finish(self, cid: str, credential: dict):
        from . import auth
        from .service import public_user
        c = self._take_challenge(cid, "signin")
        if not c:
            return 200, {"ok": False, "errors": ["that took too long; try again"]}
        found = self.find_passkey(str((credential or {}).get("id", "")))
        if not found or found[0].get("disabled") or found[1].get("rp_id") != c["rp_id"]:
            self.log("passkey_signin_failed", "warning", reason="unknown passkey")
            return 200, {"ok": False, "errors": ["this passkey is not known here"]}
        u, k = found
        import webauthn
        try:
            v = webauthn.verify_authentication_response(credential=credential, expected_challenge=c["challenge"],
                                                        expected_rp_id=c["rp_id"], expected_origin=c["origin"],
                                                        credential_public_key=_unb64(k["key"]),
                                                        credential_current_sign_count=k["sign_count"])
        except Exception as e:
            self.log("passkey_signin_failed", "warning", user=u["name"], error=str(e)[:200])
            return 200, {"ok": False, "errors": ["the passkey could not be checked"]}
        k["sign_count"], k["last_used"] = v.new_sign_count, time.time()
        u["last_seen"] = time.time()
        self.store.put_user(u)
        s = auth.new_session(u["name"])
        self.store.put_session(s)
        self.log("signin", user=u["name"], how="passkey")
        return 200, {"ok": True, "token": s["token"], "user": public_user(u)}

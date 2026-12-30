"""What changes when Sun Barons runs on AWS (ToDo 6): Cognito sign-in and EventBridge Scheduler jobs.

The same code runs on both; which one is decided at run time (`runtime.py`): on AWS the service gets a `Cloud`,
locally it gets none (SQLite, PAM, the 5-second deadline loop).

- `Cognito` checks the ID tokens the browser gets from Cognito's sign-in pages (RS256, the pool's published keys),
  and does the few admin actions the service needs (delete an account, reset a password).
- `Timers` keeps one EventBridge Scheduler one-off job per running game with a time limit, at its turn's deadline;
  it runs the Lambda once with {"starfall": "deadline", "game": id}. A new deadline replaces the job; jobs delete
  themselves once run.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.request
from datetime import datetime, timezone

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def _b64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class Cognito:
    def __init__(self, region: str, pool_id: str, client_id: str, domain: str, client=None, keys: dict | None = None, ours: bool = True):
        """`ours`: the accounts are ours to change. The test site shares the live site's sign-in, and must leave its accounts alone."""
        self.ours = ours
        self.region, self.pool_id, self.client_id, self.domain = region, pool_id, client_id, domain
        self.issuer = f"https://cognito-idp.{region}.amazonaws.com/{pool_id}"
        self._client = client
        self._keys = keys                     # kid -> public key; fetched once per Lambda instance

    @property
    def client(self):
        if self._client is None:
            import boto3
            self._client = boto3.client("cognito-idp", region_name=self.region)
        return self._client

    def _key(self, kid: str):
        if self._keys is None or kid not in self._keys:
            with urllib.request.urlopen(self.issuer + "/.well-known/jwks.json", timeout=5) as r:
                jwks = json.load(r)
            self._keys = {k["kid"]: rsa.RSAPublicNumbers(int.from_bytes(_b64(k["e"]), "big"),
                                                         int.from_bytes(_b64(k["n"]), "big")).public_key()
                          for k in jwks["keys"] if k.get("kty") == "RSA"}
        return self._keys.get(kid)

    def verify(self, token: str, now: float | None = None) -> dict | None:
        """The claims of a valid, unexpired ID token from this pool and app client, else None."""
        try:
            head_b, body_b, sig_b = token.split(".")
            head = json.loads(_b64(head_b))
            if head.get("alg") != "RS256":
                return None
            key = self._key(head["kid"])
            if key is None:
                return None
            key.verify(_b64(sig_b), f"{head_b}.{body_b}".encode(), padding.PKCS1v15(), hashes.SHA256())
            claims = json.loads(_b64(body_b))
        except Exception:
            return None
        now = time.time() if now is None else now
        if (claims.get("iss") != self.issuer or claims.get("token_use") != "id" or claims.get("aud") != self.client_id
                or claims.get("exp", 0) < now):
            return None
        return claims

    def delete_user(self, username: str) -> None:
        if self.ours:
            self.client.admin_delete_user(UserPoolId=self.pool_id, Username=username)

    def reset_password(self, username: str) -> None:
        if self.ours:
            self.client.admin_reset_user_password(UserPoolId=self.pool_id, Username=username)

    def public(self) -> dict:
        """What the browser needs to send people to the sign-in pages."""
        return {"region": self.region, "pool_id": self.pool_id, "client_id": self.client_id, "domain": self.domain}


class OfflineCognito(Cognito):
    """For trying the AWS screens on the local dev server (STARFALL_MODE=aws): no tokens are accepted (the dev users
    sign in), and nothing is sent to AWS."""

    def __init__(self):
        super().__init__("us-east-1", "offline", "offline", "cognito.invalid", keys={}, ours=False)

    def verify(self, token: str):
        return None


class Timers:
    def __init__(self, group: str, role_arn: str, target_arn: str, client=None, region: str | None = None):
        self.group, self.role_arn, self.target_arn = group, role_arn, target_arn
        self._client, self.region = client, region

    @property
    def client(self):
        if self._client is None:
            import boto3
            self._client = boto3.client("scheduler", region_name=self.region)
        return self._client

    @staticmethod
    def name(gid: str) -> str:
        return f"starfall-deadline-{gid}"

    def set(self, gid: str, at: float) -> None:
        """The game's one job, at `at` (Unix seconds); replaces any earlier one."""
        self.clear(gid)
        when = datetime.fromtimestamp(int(at) + 1, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        self.client.create_schedule(
            Name=self.name(gid), GroupName=self.group, ScheduleExpression=f"at({when})",
            ScheduleExpressionTimezone="UTC", FlexibleTimeWindow={"Mode": "OFF"}, ActionAfterCompletion="DELETE",
            Target={"Arn": self.target_arn, "RoleArn": self.role_arn,
                    "Input": json.dumps({"starfall": "deadline", "game": gid})})

    def clear(self, gid: str) -> None:
        try:
            self.client.delete_schedule(Name=self.name(gid), GroupName=self.group)
        except self.client.exceptions.ResourceNotFoundException:
            pass


class Cloud:
    """Everything AWS-only the service uses. `subscriptions`: "soon" (not on sale), "test" (FastSpring's
    test store, only for admins) or "live". `billing`: {"url", "store", "product", "price"} of the sale (ToDo 7a)."""

    def __init__(self, cognito: Cognito, timers: Timers | None, subscriptions: str = "soon",
                 billing: dict | None = None, stage: str = "live"):
        self.stage = stage                                 # "live" or "test": the site where a release is tried out
        self.cognito, self.timers, self.subscriptions, self.billing = cognito, timers, subscriptions, billing

    def public(self) -> dict:
        return {"mode": "aws", "stage": self.stage, "cognito": self.cognito.public(), "subscriptions": "live" if self.subscriptions == "live" else "soon"}


class TimedStorage:
    """Storage that keeps each running game's deadline job in step with the game (wraps the real storage on AWS).
    Every save of a game compares its deadline with the job it has (`timer_at` in the lobby record) and replaces or
    deletes the job when they differ, so no code path can forget it. A failed job change is logged, not raised: the
    game is saved, and a player looking at it also plays an overdue turn."""

    def __init__(self, store, timers: Timers, log=print):
        self._store, self._timers, self._log = store, timers, log

    def __getattr__(self, name):
        return getattr(self._store, name)

    def put_game(self, g, expect_version=None):
        m = g["meta"]
        want = m.get("deadline") if m.get("status") == "running" else None
        change = want != m.get("timer_at")
        m["timer_at"] = want
        self._store.put_game(g, expect_version)
        if change:
            try:
                self._timers.set(g["id"], want) if want else self._timers.clear(g["id"])
            except Exception as e:                        # noqa: BLE001
                self._log("timer_failed", "error", game=g["id"], error=str(e))

    def delete_game(self, gid):
        self._store.delete_game(gid)
        try:
            self._timers.clear(gid)
        except Exception as e:                            # noqa: BLE001
            self._log("timer_failed", "error", game=gid, error=str(e))

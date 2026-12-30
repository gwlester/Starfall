"""Housekeeping's line to the game engine, which runs the games (docs of the engine: "the calls of housekeeping").

The engine and we share a key. We show the engine a pass signed with it; the engine shows us one when it brings news; and we give each
player a pass for their own seat, with which the page talks to the engine during play. A pass is a signed note:
base64url(JSON {..., "until": time}) + "." + base64url(HMAC-SHA256(key, that text)).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import time
import urllib.error
import urllib.request
from urllib.parse import quote

GAME = "starfall"                          # what the engine calls us
HOUR = 3600


class EngineError(Exception):
    """The engine said no (status 4xx), or could not be reached (503)."""

    def __init__(self, status: int, code: str, problems=()):
        self.status, self.code, self.problems = status, code, [str(p) for p in problems]
        super().__init__(f"{code}: {'; '.join(self.problems)}")


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


class Engine:
    def __init__(self, url: str, key: str, timeout: float = 25):
        self.url, self.key, self.timeout = url.rstrip("/"), key.encode(), timeout

    # -- passes --------------------------------------------------------------------------------------------------
    def _pass(self, lasts: float = 300, **says) -> str:
        text = _b64(json.dumps({"game": GAME, **says, "until": int(time.time() + lasts)}, separators=(",", ":")).encode())
        return f"{text}.{_b64(hmac.new(self.key, text.encode(), hashlib.sha256).digest())}"

    def seat_pass(self, gid: str, seat: str, number: int) -> str:
        """What a player's page needs to play this seat. `number` goes up when the seat changes hands; older passes then stop."""
        return self._pass(HOUR, run=gid, seat=seat, number=number)

    def is_engine(self, given: str | None) -> bool:
        """Did the engine sign this?"""
        text, _, signed = (given or "").partition(".")
        if not hmac.compare_digest(_b64(hmac.new(self.key, text.encode(), hashlib.sha256).digest()).encode(), signed.encode()):
            return False
        says = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
        return says.get("who") == "engine" and says.get("game") == GAME and says["until"] > time.time()

    # -- calls ---------------------------------------------------------------------------------------------------
    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), method=method,
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + self._pass(who="housekeeping")})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read())
            except ValueError:
                out = {}
            raise EngineError(e.code, out.get("error", "fault"), out.get("problems", [])) from e
        except (OSError, http.client.HTTPException, ValueError) as e:
            raise EngineError(503, "engine_unreachable", [f"{type(e).__name__}: {e}"]) from e

    def new(self, gid: str, scenario: str, seats: list[dict], options: dict, seed: str | None = None) -> dict:
        """Start a game with our id. Asking twice starts one game."""
        body = {"id": gid, "scenario": scenario, "seats": seats, "options": options, "seed": seed}
        try:
            return self.call("POST", "/runs", body)
        except EngineError as e:
            if e.code != "other_run":
                raise
        self.delete(gid)                                   # left from a start that failed halfway: it never began for anybody
        return self.call("POST", "/runs", body)

    def do(self, gid: str, name: str, **args) -> dict:
        """Something only Sun Barons' plugin can do. The answer has "sync": where the game stands now (Plugin/starfall/play.py)."""
        return self.call("POST", f"/runs/{quote(gid)}/do/{name}", args)

    def events(self, gid: str, after: int) -> dict:
        """{"steps", "seats", "events", ...}: all that happened after step `after`, hidden or not."""
        return self.call("GET", f"/runs/{quote(gid)}/events?after={int(after)}")

    def delete(self, gid: str) -> None:
        self.call("POST", f"/runs/{quote(gid)}/delete", {})

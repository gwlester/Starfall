"""Calls to the JSON API as a signed-in user, through the same router the local server and AWS use."""
import json

import re

from app import auth
from app.router import Request, route
from app.service import Service
from app.storage import SqliteStorage

from .engine_here import PLAYED, page


class Api:
    """A service with "boss" (every role) and any users made with `user`; `get` and `post` answer (status, body)."""

    def __init__(self, dev=False):
        self.svc = Service(SqliteStorage(":memory:"), dev=dev)
        self.svc.bootstrap("boss")
        self.tokens = {}
        s = auth.new_session("boss")
        self.svc.store.put_session(s)
        self.tokens["boss"] = s["token"]

    def user(self, name, *roles):
        out = self.svc.signup(name, f"{name}@x.org", "password123")[1]
        self.tokens[name] = out["token"]
        self.change(name, roles=list(roles or ("join", "creator")))
        return name

    def change(self, name, **fields):
        self.svc.store.put_user(self.svc.store.get_user(name) | fields)

    def call(self, method, path, who=None, body=None, raw=None, ip="1.2.3.4", **headers):
        path, _, q = path.partition("?")
        query = dict(x.split("=", 1) for x in q.split("&") if x)
        h = {k.replace("_", "-").lower(): v for k, v in headers.items()}
        if who:
            h["authorization"] = "Bearer " + self.tokens.get(who, who)
        m = re.fullmatch(r"/api/g/([0-9a-f]+)/([a-z_]+)", path)
        if m and m.group(2) in PLAYED and self.svc.store.get_game(m.group(1)):                                      # as the page does: straight to the engine
            token = h.get("authorization", "").removeprefix("Bearer ")
            return page(self.svc, self.svc.session_user(token), m.group(1), m.group(2), body, query)
        return route(self.svc, Request(method, path, query, h, json.dumps(body or {}).encode() if raw is None else raw, ip))

    def get(self, path, who=None, **kw):
        return self.call("GET", path, who, **kw)

    def post(self, path, who=None, body=None, **kw):
        return self.call("POST", path, who, body, **kw)

    def ok(self, path, who, body=None):
        st, out = self.post(path, who, body)
        assert st == 200 and out.get("ok"), (path, st, out)
        return out

    def refused(self, path, who, body=None, says=""):
        """Answered with an error (of either kind) that contains `says`."""
        st, out = self.post(path, who, body)
        text = json.dumps(out.get("errors") or out.get("error") or "")
        assert not out.get("ok") and text != '""' and says.lower() in text.lower(), (path, st, out)
        return st

    def game(self, who, seats=None, start=False, **body):
        settings = {"opening_purchase": False} | body.pop("settings", {})
        gid = self.ok("/api/games", who, {"name": "G", "creator_plays": True, "seats": seats or [{"kind": "open"}, {"kind": "ai"}],
                                          "settings": settings} | body)["id"]
        if start:
            self.ok(f"/api/games/{gid}/start", who)
        return gid

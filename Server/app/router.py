"""The HTTP API, shared by the local server (`local/server.py`) and the AWS Lambda handler (`aws/handlers.py`).

`route(svc, req)` takes a plain request and returns (status, json body). Static files (the client) are not served here:
the local server serves them itself; on AWS CloudFront serves them from S3.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import unquote

from .terms import ALLOWED as TERMS_ALLOWED

DEV_USERS = ("player1", "player2", "player3")
MAX_BODY = 4 * 1024 * 1024

GAME_RE = re.compile(r"^/api/g/([0-9a-f]+)/([a-z_]+)$")
LOBBY_RE = re.compile(r"^/api/games/([0-9a-f]+)(?:/([a-z_]+))?$")
ADMIN_USER_RE = re.compile(r"^/api/admin/users/([A-Za-z0-9_.-]+)(/reset)?$")
ADMIN_FB_RE = re.compile(r"^/api/admin/feedback/(\d+)$")
ADMIN_END_RE = re.compile(r"^/api/admin/games/([0-9a-f]+)/end$")
ADMIN_ANN_RE = re.compile(r"^/api/admin/announcements/(\d+)/delete$")
MAP_RE = re.compile(r"^/api/maps/([A-Za-z0-9_-]+)(?:/(delete|share))?$")
ADMIN_MAP_RE = re.compile(r"^/api/admin/maps/([A-Za-z0-9_-]+)/review$")
THEME_RE = re.compile(r"^/api/themes/([A-Za-z0-9_-]+)(?:/(delete|share))?$")
ADMIN_THEME_RE = re.compile(r"^/api/admin/themes/([A-Za-z0-9_-]+)/review$")


@dataclass
class Request:
    method: str
    path: str
    query: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)      # names in lower case
    raw: bytes = b""
    ip: str = ""
    user: str | None = None                          # set by route: who made the request (for the log)

    def header(self, name: str, default=None):
        return self.headers.get(name.lower(), default)

    @property
    def token(self) -> str | None:
        """The session token from 'Authorization: Bearer <token>' (no cookies: many people block them)."""
        h = self.header("Authorization") or ""
        return h[7:].strip() if h[:7].lower() == "bearer " else None

    @property
    def local(self) -> bool:
        return self.ip in ("127.0.0.1", "::1")

    @property
    def body(self):
        if len(self.raw) > MAX_BODY:
            return None
        try:
            return json.loads(self.raw or b"{}")
        except ValueError:
            return None


def _me(svc, req: Request):
    dev = req.header("X-Dev-User")
    if svc.dev and dev in DEV_USERS:
        u = svc.ensure_dev_user(dev)
    else:
        # background checks (the game page looking for a new turn) do not keep a session alive
        u = svc.session_user(req.token, active=req.header("X-Background") != "1")
    req.user = u["name"] if u else None
    return u


# On AWS, Cognito's sign-in pages do these (passwords, passkeys, registering); our own versions are local only.
LOCAL_ONLY = {"/api/signin", "/api/signup", "/api/me/password", "/api/passkey/begin", "/api/passkey/finish",
              "/api/me/passkeys", "/api/me/passkeys/begin", "/api/me/passkeys/finish", "/api/me/passkeys/delete"}


def route(svc, req: Request):
    """(status, body) for an /api/ request."""
    from .engine import EngineError
    from .storage import ConflictError
    if svc.cloud and req.path in LOCAL_ONLY:
        return 400, {"error": "on this server you sign in, register and manage passwords and passkeys on the sign-in pages"}
    try:
        if req.method == "GET":
            return _get(svc, req)
        if req.method == "POST":
            return _post(svc, req)
    except ConflictError:
        return 409, {"error": "someone changed this game at the same moment; try again"}
    except EngineError as e:
        svc.log("engine_error", "error", path=req.path, status=e.status, error=str(e))
        return 503, {"error": "the game engine cannot be reached just now; try again in a moment"}
    return 405, {"error": "method not allowed"}


def _get(svc, req: Request):
    p, q = req.path, req.query
    if p == "/api/version":
        return svc.versions()
    u = _me(svc, req)
    if u and u.get("guest") and not svc.guest_may("GET", p):
        return (403, {"error": "guests may only play the tutorial; register to do more"})
    if svc.needs_terms(u) and p not in TERMS_ALLOWED:
        return (403, {"error": "agree to the terms of service first", "terms": True})
    if p == "/api/me":
        return svc.me(u)
    if p == "/api/me/passkeys":
        return svc.passkeys_list(u)
    if p == "/api/me/record":
        return svc.my_record(u)
    if p == "/api/me/templates":
        return svc.templates(u)
    if p == "/api/players":
        return svc.find_players(u, q.get("q", ""))
    if p == "/api/admin/ai_record":
        return svc.admin_ai_record(u)
    if p == "/api/dev/users":
        return (200, {"users": list(DEV_USERS) if svc.dev else []})
    if p == "/api/games":
        return svc.list_games(u)
    if p == "/api/tutorials":
        return svc.tutorials(u)
    if p == "/api/options":
        return svc.creation_options(u)
    if p == "/api/maps":
        return svc.maps_list(u)
    if p == "/api/admin/maps":
        return svc.admin_maps(u)
    m = MAP_RE.match(p)
    if m and not m.group(2):
        return svc.map_get(u, m.group(1))
    if p == "/api/themes":
        return svc.themes_list(u)
    if p == "/api/admin/themes":
        return svc.admin_themes(u)
    m = THEME_RE.match(p)
    if m and not m.group(2):
        return svc.theme_get(u, m.group(1))
    if p == "/api/admin/users":
        return svc.admin_users(u)
    if p == "/api/admin/feedback":
        return svc.admin_feedback(u)
    if p == "/api/admin/announcements":
        return svc.admin_announcements(u)
    if p == "/api/admin/messages":
        return svc.admin_messages(u)
    if p == "/api/admin/games":
        return svc.admin_games(u)
    if p == "/api/admin/quick_settings":
        return svc.admin_quick_settings(u)
    if p == "/api/notices":
        return svc.notices(u)
    if p == "/api/messages":
        return svc.my_messages(u)
    m = LOBBY_RE.match(p)
    if m and not m.group(2):
        return svc.get_lobby(u, m.group(1))
    if m and m.group(2) == "map":
        return svc.lobby_map(u, m.group(1))
    if m and m.group(2) == "copy":
        return svc.copy_of(u, m.group(1))
    m = GAME_RE.match(p)
    if m and m.group(2) in ("game", "theme"):
        return svc.play(u, m.group(1), m.group(2), {}, q)
    if m and m.group(2) == "chat":
        return svc.chat(u, m.group(1), "chat", {}, q)
    return (404, {"error": "not found"})


def _post(svc, req: Request):
    p, body = req.path, req.body
    if body is None:
        return 400, {"error": "bad json"}
    if p == "/api/signin":
        st, out = svc.signin(body.get("name", ""), body.get("password", ""), local=req.local)
        return (st, out)                 # the page keeps out["token"] and sends it in a header
    if p == "/api/passkey/begin":
        return svc.passkey_signin_begin(req.header("Origin"))
    if p == "/api/passkey/finish":
        return svc.passkey_signin_finish(body.get("id", ""), body.get("credential") or {})
    if p == "/api/guest":
        return svc.start_guest(req.ip)
    if p == "/api/signup":
        st, out = svc.signup(body.get("name", ""), body.get("email", ""), body.get("password", ""),
                             body.get("display", ""), guest=svc.session_user(req.token))
        return (st, out)
    if p == "/api/signout":
        st, out = svc.signout(req.token)
        return (st, out)
    if p == "/api/engine/news":
        return svc.engine_news(req.token, body)
    u = _me(svc, req)
    if u is None:
        return (401, {"error": "sign in first"})
    if u.get("guest") and not svc.guest_may("POST", p):
        return (403, {"error": "guests may only play the tutorial; register to do more"})
    if svc.needs_terms(u) and p not in TERMS_ALLOWED:
        return (403, {"error": "agree to the terms of service first", "terms": True})
    if p == "/api/me/terms":
        return svc.agree_terms(u, str(body.get("version", "")), req.ip)
    if p == "/api/me/claim_guest":
        return svc.claim_guest(u, str(body.get("token", "")))
    if p == "/api/me/display":
        return svc.set_display(u, body.get("display", ""))
    if p == "/api/me/findable":
        return svc.set_findable(u, bool(body.get("on")))
    if p == "/api/me/templates":
        return svc.save_template(u, body.get("name"), body.get("form"), body.get("was"))
    if p == "/api/me/templates/delete":
        return svc.delete_template(u, body.get("name"))
    if p == "/api/me/passkeys/begin":
        return svc.passkey_add_begin(u, req.header("Origin"))
    if p == "/api/me/passkeys/finish":
        return svc.passkey_add_finish(u, body.get("id", ""), body.get("credential") or {}, body.get("name", ""))
    if p == "/api/me/passkeys/delete":
        return svc.passkey_delete(u, str(body.get("id", "")))
    if p == "/api/me/delete":
        return svc.delete_account(u, body.get("password", ""))
    if p == "/api/me/password":
        return svc.change_password(u, body.get("current", ""), body.get("new", ""), req.local)
    if p == "/api/games":
        return svc.create_game(u, body)
    if p == "/api/maps":
        return svc.map_save(u, body)
    if p == "/api/maps/check":
        return svc.map_check(u, body)
    m = MAP_RE.match(p)
    if m and m.group(2) == "delete":
        return svc.map_delete(u, m.group(1))
    if m and m.group(2) == "share":
        return svc.map_share(u, m.group(1), bool(body.get("public")))
    m = ADMIN_MAP_RE.match(p)
    if m:
        return svc.admin_review_map(u, m.group(1), bool(body.get("approve")), body.get("note", ""))
    if p == "/api/themes":
        return svc.theme_save(u, body)
    if p == "/api/themes/check":
        return svc.theme_check(u, body)
    m = THEME_RE.match(p)
    if m and m.group(2) == "delete":
        return svc.theme_delete(u, m.group(1))
    if m and m.group(2) == "share":
        return svc.theme_share(u, m.group(1), bool(body.get("public")))
    m = ADMIN_THEME_RE.match(p)
    if m:
        return svc.admin_review_theme(u, m.group(1), bool(body.get("approve")), body.get("note", ""))
    if p == "/api/admin/quick_settings":
        return svc.admin_quick_settings(u, body)
    if p == "/api/admin/messages":
        return svc.admin_send_message(u, body)
    if p == "/api/admin/quick":
        return svc.admin_quick_games(u, body.get("games"), body.get("time_limit"))
    if p == "/api/tutorial":
        return svc.start_tutorial(u, bool(body.get("restart")), body.get("lesson"))
    if p == "/api/feedback":
        return svc.feedback(u, body.get("game"), body)
    if p == "/api/here":
        return svc.here(u)
    if p == "/api/notices/dismiss":
        return svc.dismiss(u, body.get("id"), body.get("system_id"))
    if p == "/api/admin/announcements":
        return svc.admin_add_announcement(u, body.get("text"), body.get("start"), body.get("end"))
    m = ADMIN_END_RE.match(p)
    if m:
        return svc.admin_end_game(u, m.group(1))
    m = ADMIN_ANN_RE.match(p)
    if m:
        return svc.admin_delete_announcement(u, int(m.group(1)))
    m = LOBBY_RE.match(p)
    if m and m.group(2):
        gid, act = m.groups()
        if act == "join":
            return svc.join(u, gid, body.get("seat"), body.get("entry"), body.get("identity"), body.get("code"))
        if act == "invited":
            return svc.set_invited(u, gid, body.get("invited"))
        if act == "code":
            return svc.invite_code(u, gid, str(body.get("action", "")))
        if act == "readmit":
            return svc.readmit(u, gid, body.get("player", ""))
        if act == "identity":
            return svc.set_identity(u, gid, body.get("entry"), body.get("identity"))
        if act == "description":
            return svc.set_description(u, gid, body.get("description"))
        if act == "rules":
            return svc.set_rules(u, gid, body.get("optional_rules"), body.get("shared_research"))
        if act == "leave":
            return svc.leave(u, gid)
        if act == "start":
            return svc.start(u, gid, body.get("empty", "ai"))
        if act == "delete":
            return svc.delete_game(u, gid)
    m = GAME_RE.match(p)
    if m:
        if m.group(2) == "feedback":
            return svc.feedback(u, m.group(1), body)
        if m.group(2) in ("chat_post", "chat_delete", "chat_mute"):
            return svc.chat(u, m.group(1), m.group(2), body)
        return svc.play(u, m.group(1), m.group(2), body)
    m = ADMIN_USER_RE.match(p)
    if m:
        if m.group(2):
            return svc.admin_reset_password(u, unquote(m.group(1)))
        return svc.admin_update_user(u, unquote(m.group(1)), body.get("roles"), body.get("disabled"),
                                     body.get("system_auth"), body.get("subscribed_until"))
    m = ADMIN_FB_RE.match(p)
    if m:
        return svc.admin_feedback_done(u, int(m.group(1)), bool(body.get("done")))
    return (404, {"error": "not found"})

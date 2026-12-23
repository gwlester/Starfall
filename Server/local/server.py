"""Local server: the API and the built client (Client/build), on plain HTTP.

Run: ./run.sh run          (listens on 0.0.0.0:8080; PORT overrides)
     ./run.sh dev          (adds the player1..player3 picker and a demo game; anyone on the LAN can act as them)
     add --https (or STARFALL_HTTPS=1) to serve HTTPS with a self-signed certificate made on first use
     (Server/local/tls/); browsers warn once about it.

Data: SQLite in Server/local/data/starfall.db (STARFALL_DB overrides). Log: JSON lines in Server/local/logs/server.log,
emptied at each start (STARFALL_LOG overrides).
"""
from __future__ import annotations

import json
import os
import re
import socket
import ssl
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from app.service import Service
from app.storage import SqliteStorage

ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = Path(os.environ.get("STARFALL_LOG", ROOT / "Server" / "local" / "logs" / "server.log"))
DB_PATH = Path(os.environ.get("STARFALL_DB", ROOT / "Server" / "local" / "data" / "starfall.db"))
APP_DIR = ROOT / "Client" / "build"          # the Svelte client (npm run build in Client/), served at /
TLS_DIR = ROOT / "Server" / "local" / "tls"
DEV_USERS = ("player1", "player2", "player3")
# Demo game seats in dev mode: dev user names or "ai:<level>".
SEATS = [x.strip() for x in os.environ.get("STARFALL_SEATS", "player1,player2,player3,ai:balanced").split(",") if x.strip()]
STATIC = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
          ".png": "image/png", ".json": "application/json", ".webmanifest": "application/manifest+json",
          ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2", ".map": "application/json"}


class JsonLog:
    """One JSON object per line. The file is emptied each time the server starts."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, "w", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, event: str, level: str = "info", **fields):
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "level": level, "event": event, **fields}
        with self.lock:
            self.f.write(json.dumps(rec, default=str) + "\n")
            self.f.flush()


LOG: JsonLog | None = None


def log(event: str, level: str = "info", **fields):
    if LOG:
        LOG.write(event, level, **fields)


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
MAX_BODY = 4 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    svc: Service
    secure = False

    def log_message(self, fmt, *args):
        log("http_message", "debug", message=fmt % args)

    def log_request(self, code="-", size="-"):
        started = getattr(self, "_t0", None)
        log("request", method=self.command, path=self.path, status=int(code) if str(code).isdigit() else code,
            user=getattr(self, "_uname", None), ms=round((time.time() - started) * 1000, 1) if started else None)

    def handle_one_request(self):
        self._t0 = time.time()
        try:
            super().handle_one_request()
        except Exception:
            log("exception", "error", method=getattr(self, "command", None), path=getattr(self, "path", None),
                traceback=traceback.format_exc())
            raise

    # -- helpers ------------------------------------------------------------------------------------------
    def _send(self, status, body, ctype="application/json", cache="no-store"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def _token(self):
        """The session token from 'Authorization: Bearer <token>' (no cookies: many people block them)."""
        h = self.headers.get("Authorization") or ""
        return h[7:].strip() if h[:7].lower() == "bearer " else None

    def _local(self) -> bool:
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _me(self):
        svc = self.svc
        dev = self.headers.get("X-Dev-User")
        u = None
        if svc.dev and dev in DEV_USERS:
            u = svc.ensure_dev_user(dev)
        else:
            # background checks (the game page looking for a new turn) do not keep a session alive
            u = svc.session_user(self._token(), active=self.headers.get("X-Background") != "1")
        self._uname = u["name"] if u else None
        return u

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return None

    def _app(self, path: str):
        """The Svelte client: a file of the build, else its single-page fallback (client-side routes). A missing file
        with an extension (an icon, a script) is a 404, not the page."""
        rel = path.lstrip("/")
        f = (APP_DIR / rel).resolve() if rel else None
        if f is not None and APP_DIR.resolve() in f.parents and f.is_file() and f.suffix in STATIC:
            # file names under _app/immutable change with their content, so they may be kept for good
            cache = "public, max-age=31536000, immutable" if rel.startswith("_app/immutable/") else "no-cache"
            return self._send(200, f.read_bytes(), STATIC[f.suffix], cache)
        if "." in rel.rsplit("/", 1)[-1] and not rel.endswith(".html"):
            return self._send(404, {"error": "not found"})
        f = APP_DIR / "200.html"
        if not f.is_file():
            return self._send(404, {"error": "the client is not built (run npm run build in Client/)"})
        return self._send(200, f.read_bytes(), STATIC[".html"], "no-cache")

    # -- routes -------------------------------------------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        p = url.path
        if not p.startswith("/api/"):
            return self._app(p)
        svc, u = self.svc, self._me()
        if u and u.get("guest") and not svc.guest_may("GET", p):
            return self._send(403, {"error": "guests may only play the tutorial; register to do more"})
        if p == "/api/me":
            return self._send(*svc.me(u))
        if p == "/api/me/passkeys":
            return self._send(*svc.passkeys_list(u))
        if p == "/api/dev/users":
            return self._send(200, {"users": list(DEV_USERS) if svc.dev else []})
        if p == "/api/games":
            return self._send(*svc.list_games(u))
        if p == "/api/tutorials":
            return self._send(*svc.tutorials(u))
        if p == "/api/options":
            return self._send(*svc.creation_options(u))
        if p == "/api/maps":
            return self._send(*svc.maps_list(u))
        if p == "/api/admin/maps":
            return self._send(*svc.admin_maps(u))
        m = MAP_RE.match(p)
        if m and not m.group(2):
            return self._send(*svc.map_get(u, m.group(1)))
        if p == "/api/themes":
            return self._send(*svc.themes_list(u))
        if p == "/api/admin/themes":
            return self._send(*svc.admin_themes(u))
        m = THEME_RE.match(p)
        if m and not m.group(2):
            return self._send(*svc.theme_get(u, m.group(1)))
        if p == "/api/admin/users":
            return self._send(*svc.admin_users(u))
        if p == "/api/admin/feedback":
            return self._send(*svc.admin_feedback(u))
        if p == "/api/admin/announcements":
            return self._send(*svc.admin_announcements(u))
        if p == "/api/admin/games":
            return self._send(*svc.admin_games(u))
        if p == "/api/notices":
            return self._send(*svc.notices(u))
        m = LOBBY_RE.match(p)
        if m and not m.group(2):
            return self._send(*svc.get_lobby(u, m.group(1)))
        m = GAME_RE.match(p)
        if m and m.group(2) in ("view", "map", "report", "route", "theme"):
            return self._send(*svc.play(u, m.group(1), m.group(2), {}, q))
        if m and m.group(2) == "chat":
            return self._send(*svc.chat(u, m.group(1), "chat", {}, q))
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        p = urlparse(self.path).path
        body = self._body()
        if body is None:
            return self._send(400, {"error": "bad json"})
        svc = self.svc
        if p == "/api/signin":
            st, out = svc.signin(body.get("name", ""), body.get("password", ""), local=self._local())
            return self._send(st, out)                 # the page keeps out["token"] and sends it in a header
        if p == "/api/passkey/begin":
            return self._send(*svc.passkey_signin_begin(self.headers.get("Origin")))
        if p == "/api/passkey/finish":
            return self._send(*svc.passkey_signin_finish(body.get("id", ""), body.get("credential") or {}))
        if p == "/api/guest":
            return self._send(*svc.start_guest(self.client_address[0]))
        if p == "/api/signup":
            st, out = svc.signup(body.get("name", ""), body.get("email", ""), body.get("password", ""),
                                 body.get("display", ""), guest=svc.session_user(self._token()))
            return self._send(st, out)
        if p == "/api/signout":
            st, out = svc.signout(self._token())
            return self._send(st, out)
        u = self._me()
        if u is None:
            return self._send(401, {"error": "sign in first"})
        if u.get("guest") and not svc.guest_may("POST", p):
            return self._send(403, {"error": "guests may only play the tutorial; register to do more"})
        if p == "/api/me/display":
            return self._send(*svc.set_display(u, body.get("display", "")))
        if p == "/api/me/passkeys/begin":
            return self._send(*svc.passkey_add_begin(u, self.headers.get("Origin")))
        if p == "/api/me/passkeys/finish":
            return self._send(*svc.passkey_add_finish(u, body.get("id", ""), body.get("credential") or {}, body.get("name", "")))
        if p == "/api/me/passkeys/delete":
            return self._send(*svc.passkey_delete(u, str(body.get("id", ""))))
        if p == "/api/me/delete":
            return self._send(*svc.delete_account(u, body.get("password", "")))
        if p == "/api/me/password":
            return self._send(*svc.change_password(u, body.get("current", ""), body.get("new", ""), self._local()))
        if p == "/api/games":
            return self._send(*svc.create_game(u, body))
        if p == "/api/maps":
            return self._send(*svc.map_save(u, body))
        if p == "/api/maps/check":
            return self._send(*svc.map_check(u, body))
        m = MAP_RE.match(p)
        if m and m.group(2) == "delete":
            return self._send(*svc.map_delete(u, m.group(1)))
        if m and m.group(2) == "share":
            return self._send(*svc.map_share(u, m.group(1), bool(body.get("public"))))
        m = ADMIN_MAP_RE.match(p)
        if m:
            return self._send(*svc.admin_review_map(u, m.group(1), bool(body.get("approve")), body.get("note", "")))
        if p == "/api/themes":
            return self._send(*svc.theme_save(u, body))
        if p == "/api/themes/check":
            return self._send(*svc.theme_check(u, body))
        m = THEME_RE.match(p)
        if m and m.group(2) == "delete":
            return self._send(*svc.theme_delete(u, m.group(1)))
        if m and m.group(2) == "share":
            return self._send(*svc.theme_share(u, m.group(1), bool(body.get("public"))))
        m = ADMIN_THEME_RE.match(p)
        if m:
            return self._send(*svc.admin_review_theme(u, m.group(1), bool(body.get("approve")), body.get("note", "")))
        if p == "/api/admin/quick":
            return self._send(*svc.admin_quick_games(u, body.get("games"), body.get("time_limit")))
        if p == "/api/tutorial":
            return self._send(*svc.start_tutorial(u, bool(body.get("restart")), body.get("lesson")))
        if p == "/api/feedback":
            return self._send(*svc.feedback(u, body.get("game"), body))
        if p == "/api/notices/dismiss":
            return self._send(*svc.dismiss(u, body.get("id"), body.get("system_id")))
        if p == "/api/admin/announcements":
            return self._send(*svc.admin_add_announcement(u, body.get("text"), body.get("start"), body.get("end")))
        m = ADMIN_END_RE.match(p)
        if m:
            return self._send(*svc.admin_end_game(u, m.group(1)))
        m = ADMIN_ANN_RE.match(p)
        if m:
            return self._send(*svc.admin_delete_announcement(u, int(m.group(1))))
        m = LOBBY_RE.match(p)
        if m and m.group(2):
            gid, act = m.groups()
            if act == "join":
                return self._send(*svc.join(u, gid, body.get("seat"), body.get("entry"), body.get("identity"), body.get("code")))
            if act == "code":
                return self._send(*svc.invite_code(u, gid, str(body.get("action", ""))))
            if act == "readmit":
                return self._send(*svc.readmit(u, gid, body.get("player", "")))
            if act == "identity":
                return self._send(*svc.set_identity(u, gid, body.get("entry"), body.get("identity")))
            if act == "leave":
                return self._send(*svc.leave(u, gid))
            if act == "start":
                return self._send(*svc.start(u, gid, body.get("empty", "ai")))
            if act == "delete":
                return self._send(*svc.delete_game(u, gid))
        m = GAME_RE.match(p)
        if m:
            if m.group(2) == "feedback":
                return self._send(*svc.feedback(u, m.group(1), body))
            if m.group(2) in ("chat_post", "chat_delete", "chat_mute"):
                return self._send(*svc.chat(u, m.group(1), m.group(2), body))
            return self._send(*svc.play(u, m.group(1), m.group(2), body))
        m = ADMIN_USER_RE.match(p)
        if m:
            if m.group(2):
                return self._send(*svc.admin_reset_password(u, unquote(m.group(1))))
            return self._send(*svc.admin_update_user(u, unquote(m.group(1)), body.get("roles"), body.get("disabled"),
                                                     body.get("system_auth")))
        m = ADMIN_FB_RE.match(p)
        if m:
            return self._send(*svc.admin_feedback_done(u, int(m.group(1)), bool(body.get("done"))))
        return self._send(404, {"error": "not found"})


def make_demo(svc: Service) -> str | None:
    """Dev mode: a started demo game with the STARFALL_SEATS seats, unless one exists already."""
    if any(g["meta"]["name"] == "Demo" and g["meta"]["status"] != "finished" for g in svc.store.list_games()):
        return None
    users = [svc.ensure_dev_user(n) for n in DEV_USERS]
    first = next((s for s in SEATS if s in DEV_USERS), None)
    creator = svc.store.get_user(first) if first else users[0]
    seats = []
    for s in SEATS:
        if s.startswith("ai:"):
            seats.append({"kind": "ai", "ai_level": s[3:]})
        elif s == creator["name"]:
            seats.append({"kind": "open"})
        else:
            seats.append({"kind": "invite", "invite": s})
    _, out = svc.create_game(creator, {"name": "Demo", "seats": seats, "creator_plays": bool(first),
                                       "settings": {"opening_purchase": False}})
    if not out.get("ok"):
        print("Demo game not created: " + "; ".join(out["errors"]), flush=True)
        return None
    gid = out["id"]
    for i, s in enumerate(SEATS):
        if s in DEV_USERS and s != creator["name"]:
            svc.join(svc.store.get_user(s), gid, i, None)
    svc.start(creator, gid, "ai")
    return gid


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def tls_context() -> ssl.SSLContext:
    """A self-signed certificate for localhost, this computer's name and its LAN address, made once with openssl."""
    cert, key = TLS_DIR / "cert.pem", TLS_DIR / "key.pem"
    ip, host = lan_ip(), socket.gethostname()
    if not cert.exists() or not key.exists():
        TLS_DIR.mkdir(parents=True, exist_ok=True)
        san = f"DNS:localhost,DNS:{host},DNS:{host}.local,IP:127.0.0.1,IP:{ip}"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "825", "-subj",
                        "/CN=Starfall local server", "-addext", f"subjectAltName={san}", "-keyout", str(key),
                        "-out", str(cert)], check=True, capture_output=True)
        key.chmod(0o600)
        print(f"Made a self-signed certificate for {san} in {TLS_DIR}", flush=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert, key)
    return ctx


def daily_loop(svc: Service):
    """Housekeeping at startup and then at each 00:00 UTC."""
    while True:
        try:
            svc.daily()
        except Exception:
            log("exception", "error", where="daily_loop", traceback=traceback.format_exc())
        now = time.time()
        time.sleep(86400 - now % 86400 + 1)          # Unix time is UTC: the next multiple of a day is 00:00 UTC


def deadline_loop(svc: Service):
    while True:
        time.sleep(5)                     # real-time games have turns of a minute or more
        try:
            for gid in svc.check_deadlines():
                log("deadline_resolved", game=gid)
        except Exception:
            log("exception", "error", where="deadline_loop", traceback=traceback.format_exc())


def main():
    global LOG
    dev = "--dev" in sys.argv or os.environ.get("STARFALL_DEV") == "1"
    port = int(os.environ.get("PORT", "8080"))
    LOG = JsonLog(LOG_PATH)
    svc = Service(SqliteStorage(DB_PATH), log=log, dev=dev)
    first = svc.bootstrap()
    Handler.svc = svc
    demo = make_demo(svc) if dev else None
    threading.Thread(target=deadline_loop, args=(svc,), daemon=True).start()
    threading.Thread(target=daily_loop, args=(svc,), daemon=True).start()
    log("server_start", port=port, dev=dev, db=str(DB_PATH))
    https = "--https" in sys.argv or os.environ.get("STARFALL_HTTPS") == "1"
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    scheme = "http"
    if https:
        srv.socket = tls_context().wrap_socket(srv.socket, server_side=True)
        Handler.secure, scheme = True, "https"
    print(f"Starfall local server: {scheme}://localhost:{port}  (LAN: {scheme}://{lan_ip()}:{port})", flush=True)
    if first:
        print(f"First user created: '{first}' with every role. Sign in with your Linux password.", flush=True)
    if dev:
        print("DEV MODE: anyone who can reach the port can act as " + ", ".join(DEV_USERS) +
              (f". Demo game {demo} started." if demo else "."), flush=True)
    print(f"Data: {DB_PATH}\nLog (JSON lines, cleared at each start): {LOG_PATH}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

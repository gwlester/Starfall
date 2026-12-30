"""Local server: the API and the built client (Client/build), on plain HTTP. It also starts the game engine (engine.py) and hands
/engine/... on to it, as CloudFront does on AWS.

Run: ./run.sh run          (listens on 0.0.0.0:8200; PORT and STARFALL_HOST override)
     ./run.sh dev          (adds the player1..player3 picker and a demo game; anyone on the LAN can act as them)
     add --https (or STARFALL_HTTPS=1) to serve HTTPS with a self-signed certificate made on first use
     (Server/local/tls/); browsers warn once about it.

Data: SQLite in Server/local/data/starfall.db (STARFALL_DB overrides). Log: JSON lines in Server/local/logs/server.log,
emptied at each start (STARFALL_LOG overrides).
"""
from __future__ import annotations

import http.client
import json
import os
import signal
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
from urllib.parse import parse_qs, urlparse

from app.digest import SmtpMailer
from app.engine import Engine
from app.router import DEV_USERS, MAX_BODY, Request, route
from app.service import Service
from app.storage import SqliteStorage
from local.engine import NoEngine, Running

ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = Path(os.environ.get("STARFALL_LOG", ROOT / "Server" / "local" / "logs" / "server.log"))
DB_PATH = Path(os.environ.get("STARFALL_DB", ROOT / "Server" / "local" / "data" / "starfall.db"))
APP_DIR = Path(os.environ.get("STARFALL_PAGES", ROOT / "Client" / "build"))          # the Svelte client (npm run build in Client/), served at /
TLS_DIR = ROOT / "Server" / "local" / "tls"
# Demo game seats in dev mode: dev user names or "ai:<level>".
SEATS = [x.strip() for x in os.environ.get("STARFALL_SEATS", "player1,player2,player3,ai:balanced").split(",") if x.strip()]
ADDRESSES = json.loads((ROOT / "Client" / "src" / "lib" / "addresses.json").read_text())      # as Infrastructure/modules/site/spa.js
STATIC = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
          ".png": "image/png", ".json": "application/json", ".webmanifest": "application/manifest+json",
          ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8", ".xml": "application/xml", ".webp": "image/webp", ".woff2": "font/woff2", ".map": "application/json"}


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

    def _app(self, path: str):
        """The Svelte client: a file of the build; the ready-made page of a public address; the app's page for the app's own addresses
        (client-side routes). Anything else is a 404."""
        rel = path.lstrip("/")
        f = (APP_DIR / rel).resolve() if rel else None
        if f is not None and APP_DIR.resolve() in f.parents and f.is_file() and f.suffix in STATIC:
            # file names under _app/immutable change with their content, so they may be kept for good
            cache = "public, max-age=31536000, immutable" if rel.startswith("_app/immutable/") else "no-cache"
            return self._send(200, f.read_bytes(), STATIC[f.suffix], cache)
        if "." in rel.rsplit("/", 1)[-1] and not rel.endswith(".html"):
            return self._send(404, {"error": "not found"})
        p = [x for x in rel.split("/") if x]
        if not p or (p[0] == "how-to-play" and (len(p) == 1 or (len(p) == 2 and p[1] in ADDRESSES["guides"]))):
            f = APP_DIR / ("/".join(p or ["index"]) + ".html")
        elif p[0] in ADDRESSES["app"] or rel.endswith(".html"):
            f = APP_DIR / "200.html"
        else:
            return self._send(404, b'<!doctype html><title>Page not found</title><h1>Page not found</h1><p><a href="/">To the front page</a></p>', STATIC[".html"])
        if not f.is_file():
            return self._send(404, {"error": "the client is not built (run npm run build in Client/)"})
        return self._send(200, f.read_bytes(), STATIC[".html"], "no-cache")

    # -- routes (app/router.py, shared with AWS) ----------------------------------------------------------
    def _api(self, method: str):
        url = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if 0 < n <= MAX_BODY else (b"x" * (MAX_BODY + 1) if n else b"")
        req = Request(method, url.path, {k: v[0] for k, v in parse_qs(url.query).items()},
                      {k.lower(): v for k, v in self.headers.items()}, raw, self.client_address[0])
        st, out = route(self.svc, req)
        self._uname = req.user
        return self._send(st, out)

    def _engine(self, method: str):
        """Hand the call on to the game engine: the path without /engine, the pass and the body, nothing else."""
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, {"error": "too much"})
        at = urlparse(self.svc.engine.url)
        link = http.client.HTTPConnection(at.hostname, at.port, timeout=60)
        try:
            link.request(method, self.path.removeprefix("/engine"), self.rfile.read(n) if n else None,
                         {"Content-Type": "application/json", "Authorization": self.headers.get("Authorization", "")})
            r = link.getresponse()
            return self._send(r.status, r.read())
        except (OSError, http.client.HTTPException) as e:
            log("engine_error", "error", path=self.path, error=f"{type(e).__name__}: {e}")
            return self._send(503, {"error": "the game engine cannot be reached just now; try again in a moment"})
        finally:
            link.close()

    def do_GET(self):
        p = urlparse(self.path).path
        if p.startswith("/engine/"):
            return self._engine("GET")
        if not p.startswith("/api/"):
            return self._app(p)
        return self._api("GET")

    def do_POST(self):
        if self.path.startswith("/engine/"):
            return self._engine("POST")
        return self._api("POST")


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
                        "/CN=Sun Barons local server", "-addext", f"subjectAltName={san}", "-keyout", str(key),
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
    port = int(os.environ.get("PORT", "8200"))
    LOG = JsonLog(LOG_PATH)
    cloud = None
    if os.environ.get("STARFALL_MODE") == "aws":          # try the AWS screens and subscription rules (dev users only)
        if not dev:
            sys.exit("STARFALL_MODE=aws is for the dev server only (./run.sh dev)")
        from app.cloud import Cloud, OfflineCognito
        cloud = Cloud(OfflineCognito(), None)
    # the engine brings its news to a door of its own: plain HTTP, for this computer only (ours may be HTTPS)
    door = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    running, line = None, None
    if os.environ.get("STARFALL_ENGINE"):
        line = Engine(os.environ["STARFALL_ENGINE"], os.environ["STARFALL_ENGINE_KEY"])
    else:
        try:
            running = Running(DB_PATH.parent, f"http://127.0.0.1:{door.server_address[1]}/api/engine", LOG_PATH.parent / "engine")
        except NoEngine as e:
            sys.exit(f"Sun Barons cannot start: {e}")
        line = running.client
    svc = Service(SqliteStorage(DB_PATH), log=log, dev=dev, cloud=cloud, engine=line)
    svc.mailer = SmtpMailer.from_env(os.environ)           # the daily feedback email; None without STARFALL_SMTP_*
    svc.site_url = os.environ.get("STARFALL_URL", "").rstrip("/")
    first = svc.bootstrap()
    Handler.svc = svc
    threading.Thread(target=door.serve_forever, daemon=True).start()
    demo = make_demo(svc) if dev else None
    threading.Thread(target=deadline_loop, args=(svc,), daemon=True).start()
    threading.Thread(target=daily_loop, args=(svc,), daemon=True).start()
    log("server_start", port=port, dev=dev, db=str(DB_PATH), mode="aws" if cloud else "local", feedback_email=svc.mailer is not None)
    https = "--https" in sys.argv or os.environ.get("STARFALL_HTTPS") == "1"
    srv = ThreadingHTTPServer((os.environ.get("STARFALL_HOST", "0.0.0.0"), port), Handler)
    scheme = "http"
    if https:
        srv.socket = tls_context().wrap_socket(srv.socket, server_side=True)
        Handler.secure, scheme = True, "https"
    print(f"Sun Barons local server: {scheme}://localhost:{port}  (LAN: {scheme}://{lan_ip()}:{port})", flush=True)
    if first:
        print(f"First user created: '{first}' with every role. Sign in with your Linux password.", flush=True)
    if dev:
        print("DEV MODE: anyone who can reach the port can act as " + ", ".join(DEV_USERS) +
              (f". Demo game {demo} started." if demo else "."), flush=True)
    print(f"Data: {DB_PATH}\nLog (JSON lines, cleared at each start): {LOG_PATH}", flush=True)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if running:
            running.stop()


if __name__ == "__main__":
    main()

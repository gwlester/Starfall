"""Minimal local server for development: one demo game, dev login stub, JSON API, static viewer.

DEV ONLY. The login is a stub: anyone who can reach the port can act as any test user.
Run: ./run.sh run   (listens on 0.0.0.0:8080; override with PORT)
"""
from __future__ import annotations

import json
import os
import time
import traceback
import socket
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from engine import ai, fleets, gamemap, movement, orders, production, setup, space, turn, view
from engine.state import Settings

ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = Path(os.environ.get("STARFALL_LOG", ROOT / "Server" / "local" / "logs" / "server.log"))
# player feedback is kept across restarts (unlike the log), one JSON object per line
FEEDBACK_PATH = Path(os.environ.get("STARFALL_FEEDBACK", ROOT / "Server" / "local" / "feedback" / "feedback.jsonl"))
FEEDBACK_KINDS = ("bug", "idea", "rules", "other")
FEEDBACK_MAX = 4000


class JsonLog:
    """One JSON object per line. The file is emptied each time the server starts."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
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
VIEWER_DIR = ROOT / "Client" / "viewer"
# Seats of the demo game: dev user names, or "ai:<level>" for an AI seat (levels: cowardly, cautious, balanced,
# aggressive, random). Set STARFALL_SEATS to change it, e.g. "player1,ai:aggressive".
SEATS = [x.strip() for x in os.environ.get("STARFALL_SEATS", "player1,player2,player3,ai:balanced").split(",") if x.strip()]
DEV_USERS = {n: f"p{i + 1}" for i, n in enumerate(SEATS) if not n.startswith("ai:")}  # admin/creator have no seat


_TYPE_NAMES = {"MoveOrder": "move", "DebarkOrder": "debark", "SplitOrder": "split", "MergeOrder": "merge",
               "DissolveOrder": "dissolve", "StandingOrder": "standing", "SkipExploreOrder": "skip_explore",
               "RavageOrder": "ravage"}


class Demo:
    def __init__(self):
        self.lock = threading.Lock()
        self.gmap = gamemap.load("original")
        seats = [setup.Seat(f"AI {i + 1} ({n[3:]})", ai_level=n[3:]) if n.startswith("ai:") else setup.Seat(n, user_id=n)
                 for i, n in enumerate(SEATS)]
        self.game = setup.create_game(Settings(), seats, game_id="demo")
        for p in self.game.players:               # demo: skip the opening purchase screen (AI seats make theirs)
            setup.apply_opening_purchase(self.game, p.id, ai.opening_purchase(self.game, p.id) if p.is_ai else {})
        fleets.ensure_names(self.game)
        self.pending: dict[str, orders.OrderSet] = {}
        self.prod_pending: dict[str, orders.ProductionOrder] = {}
        self.history: dict[str, list[dict]] = {}      # per player: [{"turn": n, "events": [...]}], oldest first

    def pid_for(self, user: str | None) -> str | None:
        return DEV_USERS.get(user or "")

    # -- API actions (each returns (status, json)) ------------------------------------
    def get_view(self, pid):
        v = view.player_view(self.game, self.gmap, pid)
        v["pending"] = [{"type": _TYPE_NAMES.get(type(o).__name__, type(o).__name__), **o.__dict__}
                        for o in self.pending.get(pid, orders.OrderSet()).orders]
        v["production"] = production.status(self.game, self.gmap, pid)          # the colonies due at the end of this turn
        v["production"]["submitted"] = pid in self.prod_pending
        v["production"]["order"] = self.prod_pending[pid].colonies if pid in self.prod_pending else None
        return 200, v

    def post_production(self, pid, items):
        if not production.colony_rows(self.game, pid, due_only=True):
            return 200, {"ok": False, "errors": ["none of your colonies produces this turn"]}
        try:
            os_ = orders.parse([{"type": "production", "colonies": items}])
        except orders.OrderParseError as e:
            return 400, {"ok": False, "errors": [str(e)]}
        errors = production.validate(self.game, self.gmap, pid, os_.orders[0])
        if errors:
            log("production_rejected", "warning", user=pid, errors=errors, order=items)
            return 200, {"ok": False, "errors": errors}
        self.prod_pending[pid] = os_.orders[0]
        log("production_accepted", user=pid, colonies=len(items))
        return 200, {"ok": True}

    def get_static_map(self):
        return 200, view.static_map(self.gmap)

    def get_report(self, pid):
        return 200, {"turns": list(reversed(self.history.get(pid, [])))}        # newest turn first

    def route_preview(self, pid, fleet_id, dest):
        if "," in dest:
            try:
                dest = [float(v) for v in dest.split(",")]
            except ValueError:
                return 200, {"error": "bad destination"}
        order = orders.MoveOrder(fleet_id, dest, None)
        err, route, _star = movement._plan_move(self.game, self.gmap, pid, order)
        if err:
            return 200, {"error": err}
        f = self.game.fleets[fleet_id]
        start = movement.start_of(self.game, self.gmap, f)
        stops = movement.turn_stops(self.game, self.gmap, f, route)
        pts = [start] + [p for p in route if p != start]
        return 200, {"route": [view._pt(p) for p in route], "stops": [view._pt(p) for p in stops],
                     "length": round(space.path_length(pts), 2), "turns": len(stops)}

    def post_orders(self, pid, items):
        try:
            os_ = orders.parse(items)
        except orders.OrderParseError as e:
            return 400, {"errors": [[0, str(e)]]}
        errors = turn.validate_orders(self.game, self.gmap, pid, os_)
        if errors:
            log("orders_rejected", "warning", user=pid, errors=errors, orders=items,
                fleets=sorted(f.id for f in self.game.fleets_of(pid)))
            return 200, {"ok": False, "errors": errors}
        self.pending[pid] = os_
        log("orders_accepted", user=pid, count=len(os_.orders))
        return 200, {"ok": True}

    def reorganize(self, pid, items):
        if self.game.phase not in ("orders", "opening"):
            return 200, {"ok": False, "errors": [[0, "fleets can be reorganized only while orders are being given"]]}
        try:
            os_ = orders.parse(items)
        except orders.OrderParseError as e:
            return 400, {"errors": [[0, str(e)]]}
        errors = fleets.reorganize_now(self.game, pid, os_)
        log("reorganized", user=pid, ok=not errors, errors=errors, orders=items)
        if not errors and pid in self.pending:       # forget saved orders for fleets that no longer exist
            mine = set(self.game.fleets)
            self.pending[pid].orders = [o for o in self.pending[pid].orders
                                        if getattr(o, "fleet_id", None) is None or o.fleet_id in mine]
        return 200, ({"ok": False, "errors": errors} if errors else {"ok": True})

    def feedback(self, user, pid, body):
        text = str(body.get("text", "")).strip()
        kind = body.get("kind", "other")
        if not text:
            return 200, {"ok": False, "errors": ["write something first"]}
        if len(text) > FEEDBACK_MAX:
            return 200, {"ok": False, "errors": [f"at most {FEEDBACK_MAX} characters"]}
        if kind not in FEEDBACK_KINDS:
            kind = "other"
        rec = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "user": user, "player": pid,
               "game": self.game.id, "turn": self.game.turn, "kind": kind, "text": text,
               "context": str(body.get("context", ""))[:200]}
        FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        with FEEDBACK_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        log("feedback", user=user, kind=kind, chars=len(text))
        return 200, {"ok": True}

    def rename(self, pid, fleet_id, name):
        try:
            return 200, {"ok": True, "name": fleets.rename_fleet(self.game, pid, fleet_id, name)}
        except ValueError as e:
            return 200, {"ok": False, "error": str(e)}

    def _record(self, events, turn_no):
        for p in self.game.players:
            mine = view.report_for(events, p.id)
            hist = self.history.setdefault(p.id, [])
            if hist and hist[-1]["turn"] == turn_no:
                hist[-1]["events"] += mine
            else:
                hist.append({"turn": turn_no, "events": mine})

    def end_turn(self, pid):
        """Resolve the turn. Then keep going for as long as `pid` has nothing they could do (dev shortcut: the other
        seats are assumed to send no new orders)."""
        skipped = -1
        while True:
            for q, po in self.prod_pending.items():        # production orders travel with the turn's other orders
                self.pending.setdefault(q, orders.OrderSet()).orders.append(po)
            self.prod_pending = {}
            turn_no = self.game.turn
            ai.fill_orders(self.game, self.gmap, self.pending)
            for q in (p.id for p in self.game.players if p.is_ai):
                log("ai_orders", player=q, turn=turn_no, orders=len(self.pending[q].orders) if q in self.pending else 0)
            events = turn.resolve_turn(self.game, self.gmap, self.pending)
            self.pending = {}
            self._record(events, turn_no)
            skipped += 1
            if skipped >= 100 or self.game.phase == "finished" or turn.can_act(self.game, self.gmap, pid):
                break
        log("turn_resolved", user=pid, turn=self.game.turn, phase=self.game.phase, auto_skipped=skipped)
        return 200, {"turn": self.game.turn, "phase": self.game.phase, "auto_skipped": skipped}


class Handler(BaseHTTPRequestHandler):
    demo: Demo

    def log_message(self, fmt, *args):
        log("http_message", "debug", message=fmt % args)

    def log_request(self, code="-", size="-"):
        started = getattr(self, "_t0", None)
        log("request", method=self.command, path=self.path, status=int(code) if str(code).isdigit() else code,
            user=self.headers.get("X-Dev-User"), ms=round((time.time() - started) * 1000, 1) if started else None)

    def handle_one_request(self):
        self._t0 = time.time()
        try:
            super().handle_one_request()
        except Exception:                                    # a bug in a handler: record it, keep serving
            log("exception", "error", method=getattr(self, "command", None), path=getattr(self, "path", None),
                traceback=traceback.format_exc())
            raise

    def _send(self, status, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _user(self):
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(self.path).query)
        return self.headers.get("X-Dev-User") or (q.get("user") or [None])[0]

    def do_GET(self):
        from urllib.parse import parse_qs, urlparse
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        d = self.demo
        if u.path in ("/", "/index.html"):
            return self._send(200, (VIEWER_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/users":
            return self._send(200, {"users": list(DEV_USERS)})
        if u.path == "/api/map":
            return self._send(*d.get_static_map())
        pid = d.pid_for(self._user())
        if pid is None:
            return self._send(401, {"error": "log in as player1..player3"})
        with d.lock:
            if u.path == "/api/view":
                return self._send(*d.get_view(pid))
            if u.path == "/api/report":
                return self._send(*d.get_report(pid))
            if u.path == "/api/route":
                return self._send(*d.route_preview(pid, q.get("fleet", ""), q.get("to", "")))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        d = self.demo
        pid = d.pid_for(self._user())
        if pid is None:
            return self._send(401, {"error": "log in as player1..player3"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        with d.lock:
            if self.path == "/api/orders":
                return self._send(*d.post_orders(pid, body.get("orders", [])))
            if self.path == "/api/reorganize":
                return self._send(*d.reorganize(pid, body.get("orders", [])))
            if self.path == "/api/production":
                return self._send(*d.post_production(pid, body.get("colonies", [])))
            if self.path == "/api/rename":
                return self._send(*d.rename(pid, body.get("fleet_id", ""), body.get("name", "")))
            if self.path == "/api/feedback":
                return self._send(*d.feedback(self._user(), pid, body))
            if self.path == "/api/end_turn":
                return self._send(*d.end_turn(pid))
        self._send(404, {"error": "not found"})


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main():
    port = int(os.environ.get("PORT", "8080"))
    global LOG
    LOG = JsonLog(LOG_PATH)
    Handler.demo = Demo()
    log("server_start", port=port, engine=Handler.demo.game.engine_version)
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Starfall local server: http://localhost:{port}  (LAN: http://{lan_ip()}:{port})", flush=True)
    print("Dev users: " + ", ".join(DEV_USERS), flush=True)
    print(f"Log (JSON lines, cleared at each start): {LOG_PATH}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

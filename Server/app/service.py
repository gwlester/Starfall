"""Accounts, lobby, game creation, turns and the admin screen (ToDo rounds 24-26).

Framework-free: every public method takes the signed-in user (a dict, or None) plus plain arguments and returns
(status, json). The local server maps HTTP onto these; the Lambda handlers will do the same.

Roles (R24-1): `join` (the default for a new account: may join games that have not started), `view` (may also list
started and finished games), `creator` (may create games), `admin` (this screen). Everyone sees their own games.
"""
from __future__ import annotations

import getpass
import json
import secrets
import threading
import time

from engine import advantages, disasters, gamemap, identity, mapcheck, rules, scoring, seats as seatsmod, setup
from engine.state import AI_LEVELS, Settings

from . import auth, retention, tutorial
from .guests import Guests, is_guest
from .presence import Presence
from .quick import Quick
from .plans import Plans
from .passkeys import Passkeys
from .accounts import FORMER, FORMER_DISPLAY, Accounts
from .digest import Digest
from .messages import Messages
from .terms import VERSION as TERMS_VERSION, Terms
from .maps import RANDOM_MAP_STARS, Maps, star_odds
from .themes import Themes
from .play import GameRun
from .storage import Storage
from .talk import Talk

KICKED_POLICIES = ("ai", "remove", "freeze")
MISSED_TURN = ("kick", "skip")            # what a missed time limit does to the player
ART_SETS = ("minimal", "hitech", "retro", "parchment")   # the client's built-in looks; creators' themes are "theme:<id>" (app/themes.py)
from .retention import FINISHED_DAYS, LOBBY_DAYS  # noqa: E402  (kept here for the tests' imports)
SEAT_KINDS = ("open", "invite", "ai")


def _now() -> float:
    return time.time()


DISPLAY_MAX = 32


def check_display(d: str) -> str | None:
    if not d or len(d) > DISPLAY_MAX or any(ord(c) < 32 for c in d):
        return f"display name: 1 to {DISPLAY_MAX} characters"
    return None


def public_user(u: dict) -> dict:
    return {"name": u["name"], "display": u.get("display") or u["name"], "email": u.get("email", ""), "roles": list(u.get("roles", [])),
            "disabled": bool(u.get("disabled")), "system_auth": bool(u.get("system_auth")),
            "has_password": bool(u.get("pw_hash")), "guest": bool(u.get("guest")), "passkeys": len(u.get("passkeys", [])), "created": u.get("created"), "last_seen": u.get("last_seen"),
            "subscribed_until": u.get("subscribed_until"), "bought_until": u.get("bought_until"), "via": u.get("via")}


def cognito_via(claims: dict) -> str:
    """How a Cognito account signs in: "google", "facebook" (no password of ours), or "cognito"."""
    ids = claims.get("identities")
    if isinstance(ids, str):
        try:
            ids = json.loads(ids)
        except ValueError:
            ids = None
    name = (ids[0].get("providerName") if isinstance(ids, list) and ids and isinstance(ids[0], dict) else "") or ""
    return name.lower() or "cognito"


def cognito_name(claims: dict) -> str:
    """Our user name for a Cognito account: its user name, lower case, made to fit NAME_RE (people who sign in with
    Google or Facebook get names like google_1234)."""
    raw = (claims.get("cognito:username") or claims.get("sub") or "user").lower()
    name = "".join(c if c.isalnum() or c in "_.-" else "-" for c in raw)
    if not name[:1].isalpha():
        name = "u" + name
    return (name + "___")[:max(3, min(len(name), 24))]


def has(u: dict | None, role: str) -> bool:
    return bool(u) and not u.get("disabled") and role in u.get("roles", [])


class Service(Talk, Maps, Themes, Guests, Quick, Presence, Passkeys, Accounts, Plans, Digest, Messages, Terms):
    def __init__(self, store: Storage, log=None, dev: bool = False, cloud=None):
        self.store = store
        self.cloud = cloud                                    # app.cloud.Cloud on AWS, None on the local server
        self.terms_version = TERMS_VERSION if cloud else None
        self.auth_times: dict[str, float] = {}                # AWS: user -> when they last typed their password
        self.log = log or (lambda *a, **k: None)
        self.dev = dev
        self.lock = threading.RLock()
        self.maps: dict[str, gamemap.GameMap] = {}          # built-in maps by id
        self.game_maps: dict[str, gamemap.GameMap] = {}     # a game's own copy, by game id
        self.runs: dict[str, tuple[int, GameRun]] = {}       # game id -> (version, run): cache of loaded games

    # -- first start --------------------------------------------------------------------------------------
    def bootstrap(self, os_user: str | None = None) -> str | None:
        """With no users yet, create one named after the person running the server, with every role, who signs in
        with their Linux password through PAM (R26-3). Returns the name created, if any."""
        if self.store.count_users():
            return None
        name = (os_user or getpass.getuser()).lower()
        self.store.put_user({"name": name, "email": "", "roles": list(auth.ROLES), "pw_hash": None, "first": True,
                             "system_auth": True, "disabled": False, "created": _now(), "last_seen": None})
        self.log("bootstrap_user", user=name)
        return name

    def ensure_dev_user(self, name: str) -> dict:
        u = self.store.get_user(name)
        if not u:
            u = {"name": name, "email": f"{name}@example.invalid", "roles": ["join", "creator"],
                 "pw_hash": auth.hash_password(name + "-dev"), "system_auth": False, "disabled": False,
                 "created": _now(), "last_seen": None}
            self.store.put_user(u)
        return u

    # -- accounts -----------------------------------------------------------------------------------------
    def display_of(self, name: str | None) -> str | None:
        """The name others see for a user (their sign-in name until they set one)."""
        if not name:
            return name
        if name == FORMER:
            return FORMER_DISPLAY
        u = self.store.get_user(name)
        return (u.get("display") or u["name"]) if u else name

    def signup(self, name: str, email: str, password: str, display: str = "", guest: dict | None = None):
        """A new account. `guest`: the guest registering from the same browser; their lessons pass to the account."""
        name = (name or "").strip()
        display = " ".join((display or "").split()) or name
        err = auth.check_name(name) or check_display(display) or auth.check_new_password(password)
        if not err and not auth.EMAIL_RE.match(email or ""):
            err = "email: that does not look like an email address"
        if err:
            return 200, {"ok": False, "errors": [err]}
        with self.lock:
            if self.store.get_user(name):
                return 200, {"ok": False, "errors": ["that user name is taken"]}
            self.store.put_user({"name": name.lower(), "display": display, "email": email.strip(), "roles": ["join"],
                                 "pw_hash": auth.hash_password(password), "system_auth": False, "disabled": False,
                                 "created": _now(), "last_seen": None})
            if is_guest(guest):
                self._claim_guest(guest, name)
        self.log("signup", user=name.lower())
        return self.signin(name, password, local=False)

    def signin(self, name: str, password: str, local: bool):
        u = self.store.get_user((name or "").strip())
        ok = False
        if u and not u.get("disabled"):
            if u.get("system_auth"):                   # an admin marked this user: PAM only, from anywhere
                ok = auth.system_password_ok(u["name"], password or "")
            else:
                ok = auth.check_password(password or "", u.get("pw_hash"))
        if not ok:
            self.log("signin_failed", "warning", user=(name or "").lower(), local=local)
            return 200, {"ok": False, "errors": ["wrong user name or password"]}
        s = auth.new_session(u["name"])
        self.store.put_session(s)
        u["last_seen"] = _now()
        self.store.put_user(u)
        self.log("signin", user=u["name"])
        return 200, {"ok": True, "token": s["token"], "user": public_user(u)}

    def session_user(self, token: str | None, active: bool = True) -> dict | None:
        """The user of a live session. `active` (a player action, not a background check) extends the session.
        On AWS a token with three dot-separated parts is a Cognito ID token; guests keep sessions of our own."""
        if not token:
            return None
        if self.cloud and token.count(".") == 2:
            return self._cognito_user(token)
        s = self.store.get_session(token)
        now = _now()
        if not s or s["expires"] < now or s.get("max", s["expires"]) < now:
            if s:
                self.store.delete_session(token)
            return None
        if active and auth.touch(s, now):
            self.store.put_session(s)
        u = self.store.get_user(s["user"])
        return None if not u or u.get("disabled") else u

    def _cognito_user(self, token: str) -> dict | None:
        """The account of a Cognito ID token; made on its first sign-in with the join and creator roles (every role
        for a member of the Cognito group "admin", which Terraform gives the owner)."""
        claims = self.cloud.cognito.verify(token)
        if not claims:
            return None
        name = cognito_name(claims)
        now = _now()
        u = self.store.get_user(name)
        if u and u.get("sub") and u["sub"] != claims.get("sub"):          # two Cognito names that map to one of ours
            name = (name[:19] + "-" + claims.get("sub", "x")[:4]).lower()
            u = self.store.get_user(name)
        groups = claims.get("cognito:groups") or []
        if not u:
            u = {"name": name, "sub": claims.get("sub"), "cognito_user": claims.get("cognito:username"), "display": (claims.get("name") or claims.get("preferred_username")
                 or name)[:32], "roles": list(auth.ROLES) if "admin" in groups else ["join", "creator"],
                 "disabled": False, "created": now, "last_seen": now, "via": cognito_via(claims),
                 "email": claims.get("email", "") if claims.get("email_verified") in (True, "true") else ""}
            self.store.put_user(u)
            self.log("signup", user=name, via="cognito")
        elif "admin" in groups and "admin" not in u.get("roles", []):
            u["roles"] = list(auth.ROLES)
            self.store.put_user(u)
        if u.get("disabled"):
            return None
        if now - (u.get("last_seen") or 0) > 86400:          # once a day: moves the 6-month clean-up date on
            u["last_seen"] = now
            self.store.put_user(u)
        self.auth_times[name] = float(claims.get("auth_time") or 0)
        return u

    def claim_guest(self, u, guest_token: str):
        """AWS: a guest who registered through Cognito brings their lessons along (the browser kept the guest's
        token across the sign-in pages)."""
        if not u or u.get("guest"):
            return 401, {"error": "sign in first"}
        s = self.store.get_session(guest_token or "")
        guest = self.store.get_user(s["user"]) if s else None
        if not is_guest(guest):
            return 200, {"ok": False}
        with self.lock:
            self._claim_guest(guest, u["name"])
        return 200, {"ok": True}

    def signout(self, token: str | None):
        if token:
            self.store.delete_session(token)
        return 200, {"ok": True}

    def me(self, u):
        out = {"user": None, "dev": self.dev, "session_minutes": auth.SESSION_IDLE_MINUTES,
               "cloud": self.cloud.public() if self.cloud else {"mode": "local"}}
        if u:
            self.note_bought(u)
            out["user"] = public_user(u)
            out["plan"] = self.plan(u)
            out["terms_needed"] = self.terms_version if self.needs_terms(u) else None
        return 200, out

    def set_display(self, u, display: str):
        if not u:
            return 401, {"error": "sign in first"}
        display = " ".join((display or "").split())
        err = check_display(display)
        if err:
            return 200, {"ok": False, "errors": [err]}
        u["display"] = display
        self.store.put_user(u)
        self.log("display_changed", user=u["name"])
        return 200, {"ok": True, "user": public_user(u)}

    def change_password(self, u, current: str, new: str, local: bool):
        if not u:
            return 401, {"error": "sign in first"}
        if u.get("system_auth"):
            return 200, {"ok": False, "errors": ["your password is this computer's account password; change it there"]}
        good = auth.check_password(current or "", u.get("pw_hash"))
        if not good:
            return 200, {"ok": False, "errors": ["current password is wrong"]}
        err = auth.check_new_password(new)
        if err:
            return 200, {"ok": False, "errors": [err]}
        u["pw_hash"] = auth.hash_password(new)
        self.store.put_user(u)
        self.log("password_changed", user=u["name"])
        return 200, {"ok": True}

    # -- admin ----------------------------------------------------------------------------------------------
    def admin_users(self, u):
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        users = self.store.list_users()
        return 200, {"users": [public_user(x) | {"terms": x.get("terms")} for x in users if not x.get("guest")],
                     "guests": sum(1 for x in users if x.get("guest")), "server_account": getpass.getuser(),
                     "pam_note": "PAM can check only the password of the account the server runs as, unless it runs as root."}

    def admin_update_user(self, u, name: str, roles=None, disabled=None, system_auth=None, subscribed_until=None):
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        t = self.store.get_user(name)
        if not t:
            return 404, {"error": "no such user"}
        if roles is not None:
            roles = [r for r in auth.ROLES if r in roles]
            if t["name"] == u["name"] and "admin" not in roles:
                return 200, {"ok": False, "errors": ["you cannot remove your own admin role"]}
            t["roles"] = roles
        if disabled is not None:
            if t["name"] == u["name"] and disabled:
                return 200, {"ok": False, "errors": ["you cannot disable your own account"]}
            t["disabled"] = bool(disabled)
            if t["disabled"]:
                self.store.delete_sessions_of(t["name"])
        if subscribed_until is not None:                 # by hand, beside a bought one; 0 ends it
            t["subscribed_until"] = float(subscribed_until) if subscribed_until else None
            self.log("admin_subscription", by=u["name"], user=t["name"], until=t["subscribed_until"])
        if system_auth is not None:
            if t["name"] == u["name"] and not system_auth and not t.get("pw_hash"):
                return 200, {"ok": False, "errors": ["set a game password first (reset it), or you could not sign in"]}
            t["system_auth"] = bool(system_auth)
            self.store.delete_sessions_of(t["name"])
        self.store.put_user(t)
        self.log("admin_user_changed", by=u["name"], user=t["name"], roles=t["roles"], disabled=t["disabled"],
                 system_auth=t.get("system_auth"))
        return 200, {"ok": True, "user": public_user(t)}

    def admin_reset_password(self, u, name: str):
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        t = self.store.get_user(name)
        if not t:
            return 404, {"error": "no such user"}
        if self.cloud:                                   # Cognito emails them a code to set a new password
            self.cloud.cognito.reset_password(t.get("cognito_user") or t["name"])
            self.log("admin_password_reset", by=u["name"], user=t["name"])
            return 200, {"ok": True, "emailed": True}
        pw = secrets.token_urlsafe(9)
        t["pw_hash"] = auth.hash_password(pw)
        t["system_auth"] = False                       # the new password is a game password
        self.store.put_user(t)
        self.store.delete_sessions_of(t["name"])
        self.log("admin_password_reset", by=u["name"], user=t["name"])
        return 200, {"ok": True, "password": pw}

    def admin_feedback(self, u):
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        return 200, {"feedback": self.store.list_feedback()}

    def admin_feedback_done(self, u, fid: int, done: bool):
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        return 200, {"ok": self.store.set_feedback_done(int(fid), done)}

    def admin_games(self, u):
        """Running games, for ending one that runs too long (R31-3)."""
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        out = []
        for rec in self.store.list_games():
            m = rec["meta"]
            if m["status"] != "running" or m.get("tutorial"):
                continue
            out.append({"id": rec["id"], "name": m["name"], "creator": m["creator"], "turn": m.get("turn"),
                        "turns": m["settings"].get("turns"), "started": m.get("started"),
                        "last_turn_at": m.get("last_turn_at") or m.get("started"),
                        "players": [self.display_of(s.get("user")) or f"AI ({s.get('ai_level')})" for s in m["seats"]]})
        return 200, {"games": out}

    def admin_end_game(self, u, gid: str):
        """An admin ends a running game now; it is scored as it stands."""
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        with self.lock:
            try:
                run, m = self._run(gid)
            except KeyError:
                return 404, {"error": "no such game, or it has not started"}
            if run.game.phase == "finished":
                return 200, {"ok": False, "errors": ["the game is already over"]}
            ev = scoring.finish(run.game, "admin")
            run._record(ev, run.game.turn)
            self._after_change(m, run)
            self._save(gid, run, m)
        self.log("game_ended_by_admin", game=gid, by=u["name"])
        return 200, {"ok": True}

    def feedback(self, u, gid: str | None, body: dict):
        if not u:
            return 401, {"error": "sign in first"}
        text = str(body.get("text", "")).strip()
        kind = body.get("kind", "other")
        if not text:
            return 200, {"ok": False, "errors": ["write something first"]}
        if len(text) > 4000:
            return 200, {"ok": False, "errors": ["at most 4000 characters"]}
        rec = {"time": _now(), "user": u["name"], "game": gid, "turn": None, "player": None,
               "kind": kind if kind in ("bug", "idea", "rules", "other") else "other", "text": text,
               "context": str(body.get("context", ""))[:200], "done": False}
        if gid:
            try:
                run, meta = self._run(gid)
                rec["turn"] = run.game.turn
                rec["player"] = self._pid_of(meta, u["name"])
            except KeyError:
                pass
        self.store.add_feedback(rec)
        self.log("feedback", user=u["name"], kind=rec["kind"], chars=len(text))
        return 200, {"ok": True}

    # -- lobby --------------------------------------------------------------------------------------------
    def _map(self, map_id: str) -> gamemap.GameMap:
        if map_id not in self.maps:
            self.maps[map_id] = gamemap.load(map_id)
        return self.maps[map_id]

    def _game_map(self, gid: str, body: dict, map_id: str) -> gamemap.GameMap:
        """The game's own copy of its map (games before item 9 use the built-in map by id)."""
        if not body.get("map"):
            return self._map(map_id)
        if gid not in self.game_maps:
            self.game_maps[gid] = gamemap.from_dict(body["map"])
        return self.game_maps[gid]

    @staticmethod
    def _n_entries(m: dict) -> int:
        return int((m.get("map") or {}).get("entries") or 4)

    @staticmethod
    def _look(m: dict) -> str:
        """The look the creator picked for the game, or "any" (each player's own). Games made before "any" existed
        say "minimal" when nobody picked: that was the create form's default."""
        a = m.get("art_set") or "any"
        return "any" if a == "minimal" and not m.get("art_fixed") else a

    @staticmethod
    def _map_summary(m: dict) -> dict:
        return m.get("map") or {"id": m["settings"].get("map_id", "original"), "name": "Original map", "entries": 4,
                                "max_players": 4, "stars": 54}

    @staticmethod
    def _pid_of(meta: dict, user: str) -> str | None:
        for i, s in enumerate(meta["seats"]):
            if s.get("user") == user:
                return f"p{i + 1}"
        return None

    def _summary(self, rec: dict, u: dict) -> dict:
        m = rec["meta"]
        me = self._pid_of(m, u["name"])
        return {"id": rec["id"], "name": m["name"], "creator": m["creator"], "status": m["status"],
                "visibility": m["visibility"], "created": m["created"], "turn": m.get("turn"),
                "started": m.get("started"), "last_turn_at": m.get("last_turn_at") or m.get("started"),
                "turns": m["settings"]["turns"], "seats": self._seats_out(m, u["name"]), "me": me,
                "race_choice": m["settings"].get("race_choice", "pick"), "taken": self._taken(m, None if not me else int(me[1:]) - 1),
                "my_move": bool(me and me in m.get("waiting", [])), "deadline": m.get("deadline"),
                "deadline_days": m["settings"].get("deadline_days"), "deadline_minutes": m["settings"].get("deadline_minutes"),
                "settings": m["settings"], "side_choice": m.get("side_choice", "pick"),
                "phase": m.get("phase"), "art_set": self._look(m), "art_name": m.get("art_name"), "can_manage": m["creator"] == u["name"] or has(u, "admin"),
                "unread": self.chat_unread(u, rec["id"], me) if me and m["status"] != "lobby" else 0,
                "tutorial": bool(m.get("tutorial")),
                "map": self._map_summary(m),
                "shared_races": bool(m["settings"].get("shared_races")),
                "auto_start": bool(m.get("auto_start") or m.get("quick")),
                "quick": bool(m.get("quick")), "solo": bool(m.get("solo")),
                "delete_at": self._delete_at(m),
                "invite_code": m.get("invite_code") if (me or m["creator"] == u["name"] or has(u, "admin")) else None}

    def _seats_out(self, m: dict, viewer: str | None = None) -> list[dict]:
        """Seats for the lobby. Who plays which race, Human or entry point stays hidden from the others (they meet in
        the game); only your own seat shows it."""
        races = identity.races()
        out = []
        for i, s in enumerate(m["seats"]):
            mine = viewer is not None and s.get("user") == viewer
            row = {"seat": i, "kind": s["kind"], "user": s.get("user"), "display": self.display_of(s.get("user")),
                   "invite": s.get("invite"), "invite_display": self.display_of(s.get("invite")),
                   "ai_level": s.get("ai_level"), "mine": mine, "chosen": bool(s.get("race")),
                   "entry": None, "race": None, "side": None, "color": None, "human_name": None}
            if mine:
                r = s.get("race")
                row.update(entry=s.get("entry"), race=r, human_name=s.get("human_name"),
                           side=races[r]["name"] if r in races else (s.get("human_name") or "Human") if r == "human" else None,
                           color=races[r]["color"] if r in races else s.get("human_color") if r == "human" else None)
            out.append(row)
        return out

    @staticmethod
    def _taken(m: dict, except_seat: int | None = None) -> dict:
        """Races and entry points other seats hold (for the pickers), without saying who."""
        races, entries = [], []
        for i, s in enumerate(m["seats"]):
            if i == except_seat:
                continue
            if s.get("race") and s["race"] != "human":
                races.append(s["race"])
            if s.get("entry"):
                entries.append(s["entry"])
        return {"races": races, "entries": entries}

    def _check_identity(self, m: dict, seat: int, ident: dict | None) -> tuple[str | None, dict]:
        """Validate a seat's race / Human choice. Returns (error, fields to store)."""
        if not ident:
            return None, {}
        if m["settings"].get("race_choice", "pick") != "pick":
            return None, {}                            # races are given out at the start
        race = ident.get("race") or None
        if race is None:
            return None, {"race": None, "human_name": None, "human_color": None}
        if race != "human":
            if race not in identity.races():
                return "unknown race", {}
            if race in self._taken(m, seat)["races"] and not m["settings"].get("shared_races"):
                return "that race is taken", {}
            return None, {"race": race, "human_name": None, "human_color": None}
        name = (ident.get("name") or "").strip()
        color = (ident.get("color") or "").lower()
        others = [x for i, x in enumerate(m["seats"]) if i != seat and x.get("race") == "human"]
        taken_colors = [x["human_color"] for x in others if x.get("human_color")]
        taken_names = [x["human_name"] for x in others if x.get("human_name")]
        if name or color:
            err = identity.check_human(name or "Humans", color or identity.free_human_color(taken_colors),
                                       taken_colors, taken_names)
            if err:
                return err, {}
        return None, {"race": "human", "human_name": name or None, "human_color": color or None}

    def list_games(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        mine, open_, others = [], [], []
        now = _now()
        for rec in self.store.list_games():
            m = rec["meta"]
            if self._expired_lobby(m, now):
                continue
            if self._pid_of(m, u["name"]) or m["creator"] == u["name"]:
                mine.append(self._summary(rec, u))
            elif m["status"] == "lobby" and has(u, "join") and (
                    m["visibility"] == "public" or any(s.get("invite") == u["name"] for s in m["seats"])):
                open_.append(self._summary(rec, u) | {"needs_subscription": bool(self.check_join(u, m))})
            elif m["status"] != "lobby" and not m.get("tutorial") and (has(u, "view") or has(u, "admin")):
                others.append(self._summary(rec, u))
        return 200, {"mine": mine, "open": open_, "others": others}

    def creation_options(self, u):
        """What the create form offers. `art_sets` are the client's built-in looks (R40-6); a game keeps the creator's choice."""
        maps = [{"id": r["id"], "name": r["name"], "max_players": r["max_players"], "stars": r["stars"],
                 "private": r["status"] != "public", "builtin": bool(r.get("builtin"))}
                for r in self._builtin_maps() + [x for x in self.store.list_maps()
                                                 if x["status"] == "public" or x.get("owner") == (u or {}).get("name")]]
        return 200, {"maps": maps, "random_map": {"min": RANDOM_MAP_STARS[0], "max": RANDOM_MAP_STARS[1]},
                     "star_odds": star_odds(), "max_players": setup.MAX_PLAYERS,
                     "ai_levels": list(AI_LEVELS) + ["random"],
                     "sides": rules.sides(), "optional_rules": rules.optional_rules()["rules"],
                     "kicked_policies": list(KICKED_POLICIES), "missed_turn": list(MISSED_TURN), "scenarios": ["standard", "space_gamer_2"],
                     "win_conditions": [{"id": k, "name": v["name"]} for k, v in scoring.WIN_CONDITIONS.items()],
                     "advantages": advantages.NAMES, "disasters": list(disasters.FREQUENCIES), "art_sets": list(ART_SETS),
                     "themes": self.themes_for(u)}

    def create_game(self, u, body: dict, extra_meta: dict | None = None):
        if not has(u, "creator"):
            return 403, {"error": "you need the creator role to create games"}
        errors = []
        name = str(body.get("name", "")).strip()[:60] or f"{u['name']}'s game"
        seats_in = body.get("seats") or []
        st = body.get("settings") or {}
        visibility = "invite" if body.get("visibility") == "invite" else "public"
        gid = secrets.token_hex(4)
        rnd_map = st.get("random_map") or None
        if rnd_map:                                          # a one-off random map for this game, made by the browser (R42-7)
            res = mapcheck.check(rnd_map)
            if not res["ok"]:
                return 200, {"ok": False, "errors": [f"random map: {e}" for e in res["errors"]]}
            map_dict = res["map"]
            n_stars = len(map_dict["stars"])
            if not RANDOM_MAP_STARS[0] <= n_stars <= RANDOM_MAP_STARS[1]:
                return 200, {"ok": False, "errors": [f"random map: {RANDOM_MAP_STARS[0]} to {RANDOM_MAP_STARS[1]} stars"]}
            map_dict |= {"id": f"random-{gid}", "name": f"Random map ({n_stars} stars)", "author": self.display_of(u["name"])}
            map_err = None
        else:
            map_err, map_dict = self.map_for_game(u, str(st.get("map_id") or "original"), visibility)
        if map_err:
            return 200, {"ok": False, "errors": [f"map: {map_err}"]}
        top = min(int(map_dict["max_players"]), len(map_dict["entries"]), setup.MAX_PLAYERS)
        if not 2 <= len(seats_in) <= top:
            errors.append(f"a game on this map has 2 to {top} seats")
        seats = []
        for i, s in enumerate(seats_in):
            kind = s.get("kind", "open")
            if kind not in SEAT_KINDS:
                errors.append(f"seat {i + 1}: unknown kind {kind!r}")
                continue
            seat = {"kind": kind, "user": None, "invite": None, "ai_level": None, "entry": None,
                    "race": None, "human_name": None, "human_color": None}
            if kind == "ai":
                lvl = s.get("ai_level", "balanced")
                if lvl not in AI_LEVELS + ("random",):
                    errors.append(f"seat {i + 1}: unknown AI level {lvl!r}")
                seat["ai_level"] = lvl
            elif kind == "invite":
                who = str(s.get("invite", "")).strip().lower()
                if not self.store.get_user(who):
                    errors.append(f"seat {i + 1}: no user called {who!r}")
                seat["invite"] = who
            if s.get("entry") is not None:
                seat["entry"] = int(s["entry"])
            if kind == "ai" and s.get("race") in identity.races():
                seat["race"] = s["race"]
            seats.append(seat)
        if body.get("creator_plays", True):                 # the creator takes the first human seat
            human = next((s for s in seats if s["kind"] in ("open", "invite") and
                          (s["kind"] == "open" or s["invite"] == u["name"])), None)
            if human is None:
                errors.append("leave an open seat for yourself, or untick 'I play in this game'")
            else:
                human["user"] = u["name"]
        try:
            settings = Settings(
                map_id=map_dict["id"], shared_races=bool(st.get("shared_races", False)),
                turns=(None if st.get("turns", 44) in (None, "", "unlimited", 0) else int(st.get("turns", 44))),
                win_conditions=[c for c in dict.fromkeys(st.get("win_conditions") or [])],
                deadline_days=(int(st["deadline_days"]) if st.get("deadline_days") else None),
                deadline_minutes=(int(st["deadline_minutes"]) if st.get("deadline_minutes") else None),
                missed_turn=str(st.get("missed_turn") or "kick"),
                scenario=st.get("scenario", "standard"),
                optional_rules=list(st.get("optional_rules", [])), kicked_policy=st.get("kicked_policy", "ai"),
                opening_purchase=bool(st.get("opening_purchase", True)), expanded_tech=bool(st.get("expanded_tech", False)),
                disasters=str(st.get("disasters") or "off"), capture_the_flag=bool(st.get("capture_the_flag", False)),
                race_choice=st.get("race_choice", "pick"), takeover_level=st.get("takeover_level", "balanced"),
                rejoin_limit=int(st.get("rejoin_limit", 0) or 0))
        except (TypeError, ValueError) as e:
            return 200, {"ok": False, "errors": [f"settings: {e}"]}
        if settings.turns is not None and not 10 <= settings.turns <= 44:
            errors.append("game length: 10 to 44 turns, or no turn limit")
        if any(c not in scoring.WIN_CONDITIONS for c in settings.win_conditions):
            errors.append("unknown way to win")
        for c in settings.win_conditions:
            need = scoring.WIN_CONDITIONS.get(c, {}).get("requires")
            if need and need not in settings.optional_rules:
                errors.append(f"{scoring.WIN_CONDITIONS[c]['name'].split(' (')[0]}: needs optional rule {need[0]}")
        if settings.disasters not in disasters.FREQUENCIES:
            errors.append("random disasters: off, rare, normal or often")
        by_id = {r["id"]: r for r in rules.optional_rules()["rules"]}
        for rid in settings.optional_rules:                 # a sub-option (e.g. A's groups of 5) needs its rule on
            parent = by_id.get(rid, {}).get("parent")
            if parent and parent != "H_victory" and parent not in settings.optional_rules:
                errors.append(f"{by_id[rid]['name']}: needs {by_id[parent]['name']}")
        if settings.turns is None and not settings.win_conditions and not settings.capture_the_flag:
            errors.append("a game with no turn limit needs at least one way to win")
        if settings.deadline_days is not None and not 1 <= settings.deadline_days <= 30:
            errors.append("turn deadline: 1 to 30 days, or none")
        if settings.deadline_minutes is not None and not 1 <= settings.deadline_minutes <= 15:
            errors.append("real-time turn time limit: 1 to 15 minutes")
        if settings.deadline_days and settings.deadline_minutes:
            errors.append("a turn time limit in days or in minutes, not both")
        if settings.missed_turn not in MISSED_TURN:
            errors.append("a missed time limit: kick or skip")
        if settings.takeover_level not in AI_LEVELS + ("random",):
            errors.append("unknown AI level for taking over")
        if not 0 <= settings.rejoin_limit <= 5:
            errors.append("rejoins: 0 to 5")
        if settings.race_choice not in ("pick", "by_seat", "random"):
            errors.append("races: pick, by_seat or random")
        if settings.kicked_policy not in KICKED_POLICIES:
            errors.append("unknown choice for a kicked player")
        entries = [s["entry"] for s in seats if s["entry"] is not None]
        n_ent = len(map_dict["entries"])
        if len(entries) != len(set(entries)) or not set(entries) <= set(range(1, n_ent + 1)):
            errors.append(f"each side (entry point 1-{n_ent}) can be taken once")
        theme_err, art_set, theme = self.theme_for_game(u, str(body.get("art_set") or "any"), visibility)
        if theme_err:
            errors.append(f"look: {theme_err}")
        guarded = "H2_draconis_guards" in settings.optional_rules or "guarded_system" in settings.win_conditions
        if guarded and not map_dict.get("guarded"):
            errors.append("this map has no guarded star (optional rule H2)")
        if not errors and body.get("me") and body.get("creator_plays", True):
            meta_try = {"settings": settings.to_dict(), "seats": seats}
            idx = next(i for i, x in enumerate(seats) if x.get("user") == u["name"])
            err, fields = self._check_identity(meta_try, idx, body["me"])
            if err:
                errors.append(f"your side: {err}")
            seats[idx].update(fields)
        ai_races = [x["race"] for x in seats if x.get("race") and x["race"] != "human"]
        if len(ai_races) != len(set(ai_races)) and not settings.shared_races:
            errors.append("each race can be taken by one seat (unless players may share a race)")
        if errors:
            return 200, {"ok": False, "errors": errors}
        counted = not (extra_meta or {}).get("quick") and not (extra_meta or {}).get("tutorial")
        if err := self.check_create(u, settings, seats, len(map_dict["stars"]), counted):
            return 200, {"ok": False, "errors": [err], "subscription": True}
        meta = {"name": name, "creator": u["name"], "created": _now(), "status": "lobby",
                "visibility": visibility,
                "map": {"id": map_dict["id"], "name": map_dict["name"], "entries": n_ent,
                        "max_players": map_dict["max_players"], "stars": len(map_dict["stars"])},
                "side_choice": "random" if body.get("side_choice") == "random" else "pick",
                "art_set": art_set, "art_fixed": art_set != "any", "art_name": theme["name"] if theme else None,
                "settings": settings.to_dict(), "seats": seats, "turn": None, "deadline": None, "waiting": [],
                "ready": [], "phase": None, "auto_start": bool(body.get("auto_start"))} | (extra_meta or {})
        if visibility == "invite":                          # the code in a copied invitation link (R44-5)
            meta["invite_code"] = secrets.token_urlsafe(6)
        self.store.put_game({"id": gid, "meta": meta, "body": {"map": map_dict} | ({"theme": theme} if theme else {})})
        if counted:
            self.note_created(u)
        self.log("game_created", game=gid, by=u["name"], seats=[s["kind"] for s in seats])
        return 200, {"ok": True, "id": gid}

    def get_lobby(self, u, gid):
        if not u:
            return 401, {"error": "sign in first"}
        rec = self.store.get_game(gid)
        if not rec:
            return 404, {"error": "no such game"}
        out = self._summary(rec, u) | {"settings": rec["meta"]["settings"]}
        if rec["meta"]["status"] == "lobby" and rec["meta"]["settings"].get("deadline_minutes"):
            out["here"] = self._here_count(rec["meta"], _now())
        if rec["meta"]["status"] != "lobby" and out["can_manage"]:
            try:
                run, _m = self._run(gid)
                out["left"] = [{"player": p.id, "user": p.user_id, "display": self.display_of(p.user_id), "how": p.left, "turn": p.left_turn,
                                "rejoin": seatsmod.can_rejoin(run.game, p.id)} for p in run.game.players if p.left]
            except KeyError:
                out["left"] = []
        return 200, out

    def lobby_map(self, u, gid):
        """The game's own copy of its map, to look at from its details: stars, clouds and entry points. The home
        stars and the guarded star stay out: they would tell players in the game where to look."""
        if not u:
            return 401, {"error": "sign in first"}
        rec = self.store.get_game(gid)
        if not rec:
            return 404, {"error": "no such game"}
        d = rec["body"].get("map") or gamemap.load_dict(rec["meta"]["settings"].get("map_id", "original"))
        return 200, {"map": {k: d[k] for k in ("id", "name", "max_players", "stars", "clouds", "entries")}}

    def join(self, u, gid, seat: int, entry: int | None, ident: dict | None = None, code: str | None = None):
        """Take a seat. In an invitation-only game: an invited player's own seat, or with the game's link code
        (from a copied invitation link) any open seat."""
        if not has(u, "join"):
            return 403, {"error": "you need the join role"}
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["status"] != "lobby":
                return 200, {"ok": False, "errors": ["this game has started"]}
            if self._pid_of(m, u["name"]):
                return 200, {"ok": False, "errors": ["you already have a seat"]}
            if not (isinstance(seat, int) and 0 <= seat < len(m["seats"])):
                return 200, {"ok": False, "errors": ["no such seat"]}
            s = m["seats"][seat]
            if s["user"] or s["kind"] == "ai" or (s["kind"] == "invite" and s["invite"] != u["name"]):
                return 200, {"ok": False, "errors": ["that seat is not free for you"]}
            if err := self.check_join(u, m):
                return 200, {"ok": False, "errors": [err], "subscription": True}
            by_code = bool(code) and bool(m.get("invite_code")) and secrets.compare_digest(str(code), m["invite_code"])
            if m["visibility"] == "invite" and not by_code and not any(x.get("invite") == u["name"] for x in m["seats"]):
                return 200, {"ok": False, "errors": ["this game is by invitation"]}
            if entry is not None and m.get("side_choice") == "pick":
                if entry not in range(1, self._n_entries(m) + 1) or any(x.get("entry") == entry for i, x in enumerate(m["seats"]) if i != seat):
                    return 200, {"ok": False, "errors": ["that side is taken"]}
                s["entry"] = entry
            err, fields = self._check_identity(m, seat, ident)
            if err:
                return 200, {"ok": False, "errors": [err]}
            s.update(fields)
            s["user"] = u["name"]
            if m["settings"].get("deadline_minutes"):
                self.store.note_here(u["name"], _now())
            away = self._give_up_away_seats(m, u["name"])
            self.store.put_game(rec, expect_version=rec["version"])
            self.log("game_joined", game=gid, user=u["name"], seat=seat)
            self._tell_away(gid, m, away)
            self._start_if_full(gid)
        return 200, {"ok": True, "away": len(away)}

    def invite_code(self, u, gid, action: str):
        """The creator (or an admin) turns an invitation-only game's link code off, or makes a new one (old links stop working)."""
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["creator"] != u["name"] and not has(u, "admin"):
                return 403, {"error": "only the creator can change the link"}
            if m["visibility"] != "invite" or m["status"] != "lobby":
                return 200, {"ok": False, "errors": ["only for an invitation-only game that has not started"]}
            if action not in ("new", "off"):
                return 200, {"ok": False, "errors": ["new or off"]}
            m["invite_code"] = secrets.token_urlsafe(6) if action == "new" else None
            self.store.put_game(rec, expect_version=rec["version"])
        self.log("invite_code", game=gid, by=u["name"], action=action)
        return 200, {"ok": True, "invite_code": m["invite_code"]}

    def set_identity(self, u, gid, entry: int | None, ident: dict | None):
        """Change your own race / Human choice or entry point before the game starts."""
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec or not u:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            pid = self._pid_of(m, u["name"])
            if m["status"] != "lobby" or not pid:
                return 200, {"ok": False, "errors": ["only before the start, in your own seat"]}
            seat = int(pid[1:]) - 1
            s = m["seats"][seat]
            if m.get("side_choice") == "pick":
                if entry is not None and (entry not in range(1, self._n_entries(m) + 1) or entry in self._taken(m, seat)["entries"]):
                    return 200, {"ok": False, "errors": ["that entry point is taken"]}
                s["entry"] = entry
            err, fields = self._check_identity(m, seat, ident)
            if err:
                return 200, {"ok": False, "errors": [err]}
            s.update(fields)
            self.store.put_game(rec, expect_version=rec["version"])
        return 200, {"ok": True}

    def readmit(self, u, gid, player: str):
        """The creator lets a kicked or resigned player back in (while they have rejoins left)."""
        with self.lock:
            try:
                run, m = self._run(gid)
            except KeyError:
                return 404, {"error": "no such game, or it has not started"}
            if m["creator"] != u["name"] and not has(u, "admin"):
                return 403, {"error": "only the creator can let a player back in"}
            if player not in [p.id for p in run.game.players]:
                return 404, {"error": "no such player"}
            err, events = seatsmod.rejoin(run.game, player)
            if err:
                return 200, {"ok": False, "errors": [err]}
            run._record(events, run.game.turn)
            self._after_change(m, run)
            self._save(gid, run, m)
        self.log("player_back", game=gid, player=player, by=u["name"])
        return 200, {"ok": True}

    def leave(self, u, gid):
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec or not u:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["status"] != "lobby":
                return 200, {"ok": False, "errors": ["the game has started"]}
            for s in m["seats"]:
                if s.get("user") == u["name"]:
                    self._free_seat(m, s)
            self.store.put_game(rec, expect_version=rec["version"])
        return 200, {"ok": True}

    def delete_game(self, u, gid):
        rec = self.store.get_game(gid)
        if not rec:
            return 404, {"error": "no such game"}
        if rec["meta"]["creator"] != u["name"] and not has(u, "admin"):
            return 403, {"error": "only the creator or an admin"}
        self.store.delete_game(gid)
        self.store.delete_chat_of(gid)
        self.runs.pop(gid, None)
        self.game_maps.pop(gid, None)
        self.log("game_deleted", game=gid, by=u["name"])
        self.refill_games()
        return 200, {"ok": True}

    def start(self, u, gid, empty: str = "ai"):
        """Start a game. Empty human seats become balanced AI seats (`empty="ai"`) or are dropped (`"drop"`)."""
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["creator"] != u["name"] and not has(u, "admin"):
                return 403, {"error": "only the creator can start the game"}
            if m["status"] != "lobby":
                return 200, {"ok": False, "errors": ["already started"]}
            seats = []
            for s in m["seats"]:
                if s["kind"] == "ai" or s.get("user"):
                    seats.append(s)
                elif empty == "ai":
                    seats.append(dict(s, kind="ai", ai_level="balanced", invite=None))
            if len(seats) < 2:
                return 200, {"ok": False, "errors": ["a game needs at least 2 seats"]}
            settings = Settings.from_dict(m["settings"])
            map_dict = rec["body"].get("map") or gamemap.load_dict(settings.map_id)
            gmap = gamemap.from_dict(map_dict)
            every = list(gmap.entries)
            rng = secrets.SystemRandom()
            taken = {s["entry"] for s in seats if s.get("entry")}
            if m.get("side_choice") == "random":
                free = list(every)
                rng.shuffle(free)
                for s in seats:
                    s["entry"] = free.pop()
            else:
                free = [e for e in setup.default_entries(len(every), len(seats)) + every if e not in taken]
                for s in seats:
                    if not s.get("entry"):
                        s["entry"] = free.pop(0)
                        taken.add(s["entry"])
                        free = [e for e in free if e not in taken]
            settings.entries = [s["entry"] for s in seats]
            def pick(s):
                return {"race": s.get("race"), "human_name": s.get("human_name"), "human_color": s.get("human_color")}
            eng_seats = [setup.Seat(s["user"], user_id=s["user"], **pick(s)) if s.get("user")
                         else setup.Seat(f"AI {i + 1}", ai_level=s["ai_level"], **pick(s)) for i, s in enumerate(seats)]
            try:
                game = setup.create_game(settings, eng_seats, game_id=gid, gmap=gmap)
            except setup.SetupError as e:
                return 200, {"ok": False, "errors": [str(e)]}
            for i, p in enumerate(game.players):        # AI seats get a readable name with their level
                if p.is_ai:
                    p.name = f"AI {i + 1} ({p.ai_level})"
            run = GameRun(game, gmap, log=self.log, map_dict=map_dict, theme=rec["body"].get("theme"))
            self.game_maps[gid] = gmap
            if game.phase == "opening" and not settings.opening_purchase:
                run.opening_defaults(pids=[p.id for p in game.players])
            else:
                run.opening_defaults()
            m["seats"] = seats
            m["status"] = "running"
            m["started"] = _now()
            m["settings"] = settings.to_dict()
            rec["body"] = run.to_body()
            m["deadline"] = _now() + settings.turn_seconds() if settings.turn_seconds() else None
            self._after_change(m, run)
            run.new_events = []
            self.store.put_game(rec, expect_version=rec["version"])
            self.runs[gid] = (rec["version"], run)
            self._game_started(gid, run, m)
        self.log("game_started", game=gid, by=u["name"], seats=len(seats))
        self.refill_games()
        return 200, {"ok": True}

    # -- playing ------------------------------------------------------------------------------------------
    def _run(self, gid) -> tuple[GameRun, dict]:
        rec = self.store.get_game(gid)
        if not rec or rec["meta"]["status"] == "lobby":
            raise KeyError(gid)
        cached = self.runs.get(gid)
        if cached and cached[0] == rec["version"]:
            return cached[1], rec["meta"]
        m = rec["meta"]
        run = GameRun.from_body(rec["body"], self._game_map(gid, rec["body"], m["settings"]["map_id"]), log=self.log)
        self.runs[gid] = (rec["version"], run)
        return run, m

    def _save(self, gid, run: GameRun, meta: dict):
        rec = {"id": gid, "meta": meta, "body": run.to_body()}
        self.store.put_game(rec, expect_version=self.runs[gid][0])
        self.runs[gid] = (rec["version"], run)
        self._publish(gid, run, meta)

    def _after_change(self, m: dict, run: GameRun):
        """Bring the lobby record up to date with the game (turn, phase, who still has to move, deadline)."""
        ended = seatsmod.check_end(run.game)
        if ended:
            run._record(ended, run.game.turn)
        m["turn"], m["phase"] = run.game.turn, run.game.phase
        if run.game.phase == "finished":
            m["status"] = "finished"
            m.setdefault("finished", _now())                 # kept FINISHED_DAYS from here
            m["waiting"] = []
            m["deadline"] = None
            return
        ready = set(m.get("ready", []))
        if run.game.phase == "opening":
            m["waiting"] = [p.id for p in run.humans() if not p.opening_done]
        else:
            m["waiting"] = run.waiting_for(ready)

    def _advance(self, gid, run: GameRun, m: dict, force: bool = False) -> int:
        """Resolve turns while every human has ended theirs (or cannot act). Returns how many were resolved."""
        n = 0
        while run.game.phase not in ("finished", "opening") and n < 100:
            ready = set(m.get("ready", []))
            if not force and run.waiting_for(ready):
                break
            run.resolve_one()
            m["last_turn_at"] = _now()
            n += 1
            force = False
            m["ready"] = []
            d = run.game.settings.turn_seconds()
            m["deadline"] = _now() + d if d else None
            if not run.humans():                       # all-AI game (or everyone kicked): stop after one turn per call
                break
        self._after_change(m, run)
        return n

    def play(self, u, gid, action: str, body: dict, query: dict | None = None):
        """Every in-game call: view, map, report, route, orders, production, reorganize, rename, opening, end_turn,
        force_turn."""
        if not u:
            return 401, {"error": "sign in first"}
        with self.lock:
            try:
                run, m = self._run(gid)
                if action in ("view", "end_turn") and m.get("deadline") and m["deadline"] <= _now():
                    self._resolve_overdue(gid)
                    run, m = self._run(gid)
            except KeyError:
                return 404, {"error": "no such game, or it has not started"}
            pid = self._pid_of(m, u["name"])
            if action == "map":
                return run.get_static_map()
            if pid is None:
                return 403, {"error": "you have no seat in this game"}
            p = run.game.player(pid)
            q = query or {}
            if action == "view":
                self._clear_notices(u["name"], gid, "your_turn")
                st, v = run.get_view(pid)
                for r in (v.get("result") or {}).get("table", []):
                    r["display"] = self.display_of(r.get("user"))
                v["game"] = {"id": gid, "name": m["name"], "deadline": m.get("deadline"), "waiting": m.get("waiting", []),
                             "ready": pid in m.get("ready", []), "can_force": self.dev and (m["creator"] == u["name"] or has(u, "admin")),
                             "status": m["status"], "kicked_policy": run.game.settings.kicked_policy,
                             "settings": run.game.settings.to_dict(), "map": self._map_summary(m), "art_set": self._look(m),
                             "notices": self.notice_count(u), "chat_unread": self.chat_unread(u, gid, pid),
                             "options": {"expanded_tech": run.game.settings.expanded_tech, "disasters": run.game.settings.disasters,
                                         "capture_the_flag": run.game.settings.capture_the_flag,
                                         "optional_rules": list(run.game.settings.optional_rules)}}
                if m.get("tutorial"):
                    lid = m["tutorial"].get("lesson")
                    v["game"]["tutorial"] = {"step": m["tutorial"]["step"], "steps": tutorial.steps(lid),
                                             "lesson": lid or tutorial.DEFAULT, "name": tutorial.lesson(lid)["name"]}
                return st, v
            if action == "theme":                      # the game's own copy of a creator's theme (item 11)
                return 200, {"theme": run.theme}
            if action == "report":
                return run.get_report(pid)
            if action == "route":
                return run.route_preview(pid, q.get("fleet", ""), q.get("to") or q.get("dest", ""))
            if p.status != "active" or p.is_ai or p.left:
                return 200, {"ok": False, "errors": ["you are no longer playing in this game"]}
            changed = True
            if action == "orders":
                st, out = run.post_orders(pid, body.get("orders", []))
            elif action == "production":
                st, out = run.post_production(pid, body.get("colonies", []))
            elif action == "reorganize":
                st, out = run.reorganize(pid, body.get("orders", []))
            elif action == "resign":
                if body.get("confirm") is not True:
                    return 200, {"ok": False, "errors": ["confirm resigning"]}
                self._kick(run, pid, "resigned")
                m["ready"] = [x for x in m.get("ready", []) if x != pid]
                self._advance(gid, run, m)
                st, out = 200, {"ok": True}
            elif action == "label":
                err = identity.set_label(run.game, pid, body.get("player", ""), body.get("name"), body.get("color"))
                st, out = 200, ({"ok": False, "errors": [err]} if err else {"ok": True})
            elif action == "rename":
                st, out = run.rename(pid, body.get("fleet_id", ""), body.get("name", ""))
            elif action == "opening":
                st, out = run.opening(pid, body.get("buy") or {})
                if out.get("ok"):
                    self._advance(gid, run, m)
            elif action == "tutorial_next":
                st, out = self._tutorial_next(m, run, pid, str(body.get("step", "")))
            elif action in ("end_turn", "force_turn"):
                if m.get("tutorial") and action == "end_turn":
                    errs = tutorial.at_end_turn(m["tutorial"].get("lesson"), m["tutorial"]["step"], run, pid)
                    if errs:
                        return 200, {"ok": False, "errors": errs}
                if run.game.phase == "opening":
                    return 200, {"ok": False, "errors": ["make your opening purchase first"]}
                if action == "force_turn" and not (self.dev and (m["creator"] == u["name"] or has(u, "admin"))):
                    return 403, {"error": "only the creator, on a dev server"}
                turn_before = run.game.turn
                if pid not in m["ready"]:
                    m["ready"].append(pid)
                n = self._advance(gid, run, m, force=action == "force_turn")
                tsteps = tutorial.steps(m["tutorial"].get("lesson")) if m.get("tutorial") else []
                if tsteps and n and m["tutorial"]["step"] < len(tsteps) and tsteps[m["tutorial"]["step"]]["do"] == "end_turn":
                    m["tutorial"]["step"] += 1
                st, out = 200, {"ok": True, "turn": run.game.turn, "phase": run.game.phase, "resolved": n,
                                "auto_skipped": max(0, n - 1), "waiting": [run.game.player(x).name for x in m["waiting"]]
                                if run.game.turn == turn_before else []}
            else:
                return 404, {"error": "unknown action"}
            if changed:
                if action != "end_turn":
                    self._after_change(m, run)
                self._save(gid, run, m)
            return st, out

    # -- tutorial (ToDo 8) ----------------------------------------------------------------------------------
    def tutorials(self, u):
        """The lessons, and the user's practice game for each, if any."""
        if not u:
            return 401, {"error": "sign in first"}
        games = {(r["meta"]["tutorial"].get("lesson") or tutorial.DEFAULT): r for r in self.store.list_games()
                 if r["meta"].get("tutorial") and r["meta"]["creator"] == u["name"]}
        out = []
        for x in tutorial.summaries():
            r = games.get(x["id"])
            out.append(x | {"game": r["id"] if r else None,
                            "done": bool(r) and r["meta"]["tutorial"]["step"] >= len(tutorial.steps(x["id"]))})
        return 200, {"lessons": out}

    def start_tutorial(self, u, restart: bool = False, lesson: str | None = None):
        """The user's practice game for a lesson: their own, against an AI that sits still, with no deadline. Any
        account may start one; `restart` throws the old one away."""
        if not u:
            return 401, {"error": "sign in first"}
        sc = tutorial.lesson(lesson)
        if not sc:
            return 200, {"ok": False, "errors": ["no such lesson"]}
        with self.lock:
            old = next((r for r in self.store.list_games() if r["meta"].get("tutorial") and r["meta"]["creator"] == u["name"]
                        and (r["meta"]["tutorial"].get("lesson") or tutorial.DEFAULT) == sc["id"]), None)
            if old and not restart:
                return 200, {"ok": True, "id": old["id"]}
            if old:
                self.store.delete_game(old["id"])
                self.runs.pop(old["id"], None)
            gid = secrets.token_hex(4)
            settings = Settings(turns=sc["settings"]["turns"], scenario=sc["settings"]["scenario"],
                                entries=list(sc["settings"]["entries"]), opening_purchase=False)
            me, ai_ = sc["me"], sc["ai"]
            seats = [{"kind": "invite", "user": u["name"], "invite": u["name"], "ai_level": None, "entry": settings.entries[0],
                      "race": me["race"], "human_name": me["name"], "human_color": me["color"]},
                     {"kind": "ai", "user": None, "invite": None, "ai_level": ai_["ai_level"], "entry": settings.entries[1],
                      "race": ai_["race"], "human_name": None, "human_color": None}]
            game = setup.create_game(settings, [
                setup.Seat(u["name"], user_id=u["name"], race=me["race"], human_name=me["name"], human_color=me["color"]),
                setup.Seat("AI 2", ai_level=ai_["ai_level"], race=ai_["race"])], seed=sc["seed"], game_id=gid)
            game.extras["passive_ai"] = True
            game.player("p2").name = f"AI 2 ({ai_['ai_level']})"
            run = GameRun(game, self._map(settings.map_id), log=self.log)
            tutorial.apply_setup(game, run.gmap, sc.get("setup") or {})
            run.opening_defaults()
            while game.turn < sc.get("start_turn", 1):           # a lesson that begins later (production is due)
                run.resolve_one()
            m = {"name": f"Tutorial: {sc['name']}", "creator": u["name"], "created": _now(), "status": "running", "visibility": "invite",
                 "side_choice": "pick", "art_set": "any", "settings": settings.to_dict(), "seats": seats,
                 "turn": None, "deadline": None, "waiting": [], "ready": [], "phase": None, "started": _now(),
                 "tutorial": {"step": 0, "lesson": sc["id"]}}
            self._after_change(m, run)
            run.new_events = []
            rec = {"id": gid, "meta": m, "body": run.to_body()}
            self.store.put_game(rec)
            self.runs[gid] = (rec["version"], run)
        self.log("tutorial_started", game=gid, by=u["name"], lesson=sc["id"], restart=bool(old))
        return 200, {"ok": True, "id": gid}

    def _tutorial_next(self, m: dict, run: GameRun, pid: str, step_id: str):
        t = m.get("tutorial")
        if not t:
            return 200, {"ok": False, "errors": ["this is not a tutorial game"]}
        st = tutorial.steps(t.get("lesson"))
        if t["step"] >= len(st):
            return 200, {"ok": True, "step": t["step"]}
        step = st[t["step"]]
        if step["id"] != step_id:
            return 200, {"ok": False, "errors": ["the tutorial has moved on; reload"], "step": t["step"]}
        if step["do"] == "end_turn":
            return 200, {"ok": False, "errors": ["press End turn"]}
        if step["do"] in tutorial.SERVER_CHECKED:
            err = tutorial.check(step, run, pid)
            if err:
                return 200, {"ok": False, "errors": [err]}
        t["step"] += 1
        return 200, {"ok": True, "step": t["step"]}

    @staticmethod
    def _delete_at(m: dict) -> float | None:
        return retention.game_delete_at(m)

    @classmethod
    def _expired_lobby(cls, m: dict, now: float) -> bool:
        """Past its clean-up time: an old unstarted or finished game (named before finished games had one)."""
        at = cls._delete_at(m)
        return at is not None and at < now

    def expire_lobbies(self, now: float | None = None) -> list[str]:
        """Unstarted games LOBBY_DAYS old and games finished FINISHED_DAYS ago go, with their chat (daily; on AWS a
        DynamoDB TTL, which may lag, so lists skip them too)."""
        now = now or _now()
        gone = []
        with self.lock:
            for rec in self.store.list_games():
                if self._expired_lobby(rec["meta"], now):
                    self.store.delete_game(rec["id"])
                    self.store.delete_chat_of(rec["id"])
                    self.runs.pop(rec["id"], None)
                    gone.append(rec["id"])
                    self.log("lobby_expired" if rec["meta"]["status"] == "lobby" else "finished_expired", game=rec["id"])
        return gone

    # -- AWS events (aws/handlers.py) -------------------------------------------------------------------------
    def deadline_job(self, gid: str) -> bool:
        """A game's EventBridge Scheduler job fired: play its overdue turn, if it still is."""
        with self.lock:
            try:
                return self._resolve_overdue(gid)
            except KeyError:
                return False

    def ttl_removed(self, pk: str, record: dict) -> None:
        """DynamoDB's TTL deleted an item (its old image's record): do what has to follow."""
        kind, _, key = pk.partition("#")
        if kind == "game":                    # an unstarted or long-finished game: its body and chat go too
            self.store.delete_game(key)
            self.store.delete_chat_of(key)
            self.runs.pop(key, None)
            self.log("game_expired", game=key)
        elif kind == "user":                  # six months without a sign-in
            self.delete_user(key, "inactive")
            if self.cloud and record.get("sub"):
                self.store.delete_subscription(record["sub"])
                try:
                    self.cloud.cognito.delete_user(record.get("cognito_user") or key)
                except Exception as e:        # noqa: BLE001  (already gone from Cognito)
                    self.log("cognito_delete_failed", "warning", user=key, error=str(e))
        elif kind == "session" and record.get("guest"):   # a guest idle for GUEST_DAYS: the guest and their lessons
            name = record["user"]
            with self.lock:
                for rec in self.store.list_games():
                    if rec["meta"].get("creator") == name:
                        self.store.delete_game(rec["id"])
                        self.runs.pop(rec["id"], None)
                self.store.delete_sessions_of(name)
                self.store.delete_user(name)
            self.log("guest_deleted", user=name)

    # -- once a day ----------------------------------------------------------------------------------------
    def daily(self, now: float | None = None) -> dict:
        """Housekeeping run at startup and at 00:00 UTC on the local server. On AWS DynamoDB's TTL and schedules do the same (aws/handlers.py)."""
        now = now or _now()
        out = {"games_expired": self.expire_lobbies(now),
               "accounts_deleted": self.delete_inactive(now)}
        self.refill_games(now=now)                       # as on AWS (aws/handlers.py): new games in place of the expired
        self.log("daily", **{k: len(v) for k, v in out.items()})
        self.feedback_digest(now)
        return out

    # -- deadlines -----------------------------------------------------------------------------------------
    def check_deadlines(self, now: float | None = None) -> list[str]:
        """Resolve overdue turns (see `_resolve_overdue`). Called every 5 seconds by the local server (on AWS by a
        schedule; a player looking at the game also resolves an overdue turn). Returns the games resolved."""
        now = now or _now()
        done = []
        self.store.delete_expired_sessions(now)
        if now - getattr(self, "_guests_cleaned", 0) > 3600:
            self._guests_cleaned = now
            self.clean_guests(now)
        for rec in self.store.list_games():
            m = rec["meta"]
            if m["status"] != "running" or not m.get("deadline") or m["deadline"] > now:
                continue
            with self.lock:
                if not self._resolve_overdue(rec["id"], now):
                    continue
            done.append(rec["id"])
        return done

    def _resolve_overdue(self, gid: str, now: float | None = None) -> bool:
        """Play a turn whose time limit has passed (call with the lock held). Whoever could act and did not end their
        turn is kicked (with the game's policy) or, if the game says so, skipped: their turn is played as if they had
        ended it without orders. Also run when a player looks at the game, so real-time games do not wait for the
        minute tick. Returns whether a turn was played."""
        now = now or _now()
        run, m = self._run(gid)
        if m["status"] != "running" or not m.get("deadline") or m["deadline"] > now:
            return False
        if run.game.phase == "opening":
            run.opening_defaults(pids=[p.id for p in run.game.players])
        else:
            for pid in run.waiting_for(set(m.get("ready", []))):
                if run.game.settings.missed_turn == "skip":
                    run.pending.pop(pid, None)
                    run.prod_pending.pop(pid, None)
                    run._record(seatsmod.skip(run.game, pid), run.game.turn)
                    self.log("turn_skipped", game=gid, player=pid, turn=run.game.turn)
                else:
                    self._kick(run, pid)
        self._advance(gid, run, m, force=True)
        self._save(gid, run, m)
        return True

    def _kick(self, run: GameRun, pid: str, how: str = "kicked"):
        events = seatsmod.leave(run.game, pid, how)
        self.log("player_left", game=run.game.id, player=pid, how=how, policy=run.game.settings.kicked_policy)
        run._record(events + seatsmod.check_end(run.game), run.game.turn)

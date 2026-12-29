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

from board import gamemap, identity, mapcheck, rules
from board.settings import ADVANTAGES, AI_LEVELS, DISASTERS, MAX_PLAYERS, WIN_CONDITIONS, Settings, endless, people_win

from . import auth
from .engine import Engine
from .guests import Guests, is_guest
from .presence import Presence
from .quick import Quick
from .plans import Plans
from .passkeys import Passkeys
from .accounts import FORMER, FORMER_DISPLAY, Accounts
from . import describe
from .records import Records
from .invites import Invites, names
from .templates import Templates, asked
from .digest import Digest
from .messages import Messages
from .terms import VERSION as TERMS_VERSION, Terms
from .maps import RANDOM_MAP_STARS, Maps, star_odds
from .themes import Themes
from .version import Versions
from .playing import Playing
from .storage import Storage
from .talk import Talk

KICKED_POLICIES = ("ai", "remove", "freeze")
MISSED_TURN = ("kick", "skip")            # what a missed time limit does to the player
ART_SETS = ("minimal", "hitech", "retro", "parchment")   # the client's built-in looks; creators' themes are "theme:<id>" (app/themes.py)
from .retention import FINISHED_DAYS, LOBBY_DAYS  # noqa: E402,F401  (kept here for the tests' imports)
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
            "subscribed_until": u.get("subscribed_until"), "bought_until": u.get("bought_until"), "via": u.get("via"), "findable": not u.get("unlisted")}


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


class Service(describe.Describe, Records, Invites, Templates, Playing, Talk, Maps, Themes, Guests, Quick, Presence, Passkeys, Accounts, Plans, Digest, Messages, Terms, Versions):
    def __init__(self, store: Storage, log=None, dev: bool = False, cloud=None, engine: Engine | None = None):
        self.store = store
        self.engine = engine                                  # the game engine, which runs the games
        self.cloud = cloud                                    # app.cloud.Cloud on AWS, None on the local server
        self.terms_version = TERMS_VERSION if cloud else None
        self.auth_times: dict[str, float] = {}                # AWS: user -> when they last typed their password
        self.log = log or (lambda *a, **k: None)
        self.dev = dev
        self.lock = threading.RLock()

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
        """Running games, for ending one that runs too long (R31-3), and those not started, people's own before the quick games."""
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        out, waiting, now = [], [], _now()
        for rec in self.store.list_games():
            m = rec["meta"]
            if m["status"] == "lobby" and not self._expired_lobby(m, now):
                waiting.append({"id": rec["id"], "name": m["name"], "creator": m["creator"], "created": m["created"], "quick": bool(m.get("quick")), "public": m["visibility"] == "public",
                                "players": [self.display_of(s["user"]) for s in m["seats"] if s.get("user")], "ais": sum(s["kind"] == "ai" for s in m["seats"]),
                                "free": sum(s["kind"] != "ai" and not s.get("user") for s in m["seats"]), "delete_at": self._delete_at(m)})
            if m["status"] != "running" or m.get("tutorial"):
                continue
            out.append({"id": rec["id"], "name": m["name"], "creator": m["creator"], "turn": m.get("turn"),
                        "turns": m["settings"].get("turns"), "started": m.get("started"),
                        "last_turn_at": m.get("last_turn_at") or m.get("started"),
                        "players": [self.display_of(s.get("user")) or f"AI ({s.get('ai_level')})" for s in m["seats"]]})
        return 200, {"games": out, "waiting": sorted(waiting, key=lambda g: (g["quick"], not g["players"], g["created"]))}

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
                meta = self._game(gid)["meta"]
                rec["turn"] = meta["turn"]
                rec["player"] = self._pid_of(meta, u["name"])
            except KeyError:
                pass
        self.store.add_feedback(rec)
        self.log("feedback", user=u["name"], kind=rec["kind"], chars=len(text))
        return 200, {"ok": True}

    # -- lobby --------------------------------------------------------------------------------------------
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
    def _invited(m: dict, name: str) -> bool:
        return name in m.get("invited", []) or any(s.get("invite") == name for s in m["seats"])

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
                "delete_at": self._delete_at(m), "about": describe.first_line(m.get("description", "")),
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
                    m["visibility"] == "public" or self._invited(m, u["name"])):
                open_.append(self._summary(rec, u) | {"needs_subscription": bool(self.check_join(u, m))})
            elif m["status"] != "lobby" and not m.get("tutorial") and (has(u, "view") or has(u, "admin")):
                others.append(self._summary(rec, u))
        return 200, {"mine": mine, "open": open_, "others": others}

    def creation_options(self, u):
        """What the create form offers. `art_sets` are the client's built-in looks (R40-6); a game keeps the creator's choice."""
        maps = [{"id": r["id"], "name": r["name"], "max_players": r["max_players"], "stars": r["stars"],
                 "terran_goal": r.get("terran_goal") or rules.terran_goal(self.store.get_map(r["id"])["map"]["stars"]),      # (a map saved before does not have it)
                 "private": r["status"] != "public", "builtin": bool(r.get("builtin"))}
                for r in self._builtin_maps() + [x for x in self.store.list_maps()
                                                 if x["status"] == "public" or x.get("owner") == (u or {}).get("name")]]
        return 200, {"maps": maps, "random_map": {"min": RANDOM_MAP_STARS[0], "max": RANDOM_MAP_STARS[1], "terran_goal_per_star": rules.terran_goal_per_star()},
                     "star_odds": star_odds(), "max_players": MAX_PLAYERS,
                     "ai_levels": list(AI_LEVELS) + ["random"],
                     "sides": rules.sides(), "optional_rules": rules.optional_rules()["rules"],
                     "kicked_policies": list(KICKED_POLICIES), "missed_turn": list(MISSED_TURN), "scenarios": ["standard", "space_gamer_2"],
                     "win_conditions": [{"id": k, "name": v["name"]} for k, v in WIN_CONDITIONS.items()],
                     "advantages": ADVANTAGES, "disasters": list(DISASTERS), "art_sets": list(ART_SETS),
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
        top = min(int(map_dict["max_players"]), len(map_dict["entries"]), MAX_PLAYERS)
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
        invited, wrong = self._check_invited(u, body.get("invited"))
        errors += wrong
        wanted = asked(seats)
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
                opening_purchase=bool(st.get("opening_purchase", True)) and st.get("scenario", "standard") == "standard", expanded_tech=bool(st.get("expanded_tech", False)),
                shared_research=bool(st.get("shared_research", True)),
                disasters=str(st.get("disasters") or "off"), capture_the_flag=bool(st.get("capture_the_flag", False)),
                bioweapons=bool(st.get("bioweapons", False)),
                race_choice=st.get("race_choice", "pick"), takeover_level=st.get("takeover_level", "balanced"),
                rejoin_limit=int(st.get("rejoin_limit", 0) or 0))
        except (TypeError, ValueError) as e:
            return 200, {"ok": False, "errors": [f"settings: {e}"]}
        if settings.turns is not None and not 44 <= settings.turns <= 999:
            errors.append("game length: 44 turns or more (up to 999), or no turn limit")
        settings.win_conditions = people_win(settings.win_conditions, sum(s["kind"] != "ai" for s in seats))
        if any(c not in WIN_CONDITIONS for c in settings.win_conditions):
            errors.append("unknown way to win")
        settings.terran_goal = rules.terran_goal(map_dict["stars"]) if "terran10" in settings.win_conditions else None
        for c in settings.win_conditions:
            need = WIN_CONDITIONS.get(c, {}).get("requires")
            if need and need not in settings.optional_rules:
                errors.append(f"{WIN_CONDITIONS[c]['name'].split(' (')[0]}: needs optional rule {need[0]}")
        if settings.disasters not in DISASTERS:
            errors.append("random disasters: off, rare, normal or often")
        about = describe.clean(body.get("description"))
        if len(about) > describe.MOST:
            errors.append(f"the description has {len(about)} characters; at most {describe.MOST}")
        by_id = {r["id"]: r for r in rules.optional_rules()["rules"]}
        for rid in settings.optional_rules:                 # a sub-option (e.g. A's groups of 5) needs its rule on
            parent = by_id.get(rid, {}).get("parent")
            if parent and parent != "H_victory" and parent not in settings.optional_rules:
                errors.append(f"{by_id[rid]['name']}: needs {by_id[parent]['name']}")
        if why := endless(settings, sum(s["kind"] != "ai" for s in seats)):
            errors.append(why)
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
        meta = {"name": name, "description": about, "creator": u["name"], "created": _now(), "status": "lobby",
                "visibility": visibility,
                "map": {"id": map_dict["id"], "name": map_dict["name"], "entries": n_ent,
                        "max_players": map_dict["max_players"], "stars": len(map_dict["stars"])},
                "side_choice": "random" if body.get("side_choice") == "random" else "pick",
                "art_set": art_set, "art_fixed": art_set != "any", "art_name": theme["name"] if theme else None,
                "settings": settings.to_dict(), "seats": seats, "turn": None, "deadline": None, "waiting": [],
                "ready": [], "phase": None, "auto_start": bool(body.get("auto_start")), "asked": wanted, "invited": invited} | (extra_meta or {})
        if visibility == "invite":                          # the code in a copied invitation link (R44-5)
            meta["invite_code"] = secrets.token_urlsafe(6)
        self.store.put_game({"id": gid, "meta": meta, "body": {"map": map_dict} | ({"theme": theme} if theme else {})})
        if counted:
            self.note_created(u)
        self._tell_invited(gid, meta, names(meta))
        self.log("game_created", game=gid, by=u["name"], seats=[s["kind"] for s in seats])
        return 200, {"ok": True, "id": gid}

    def get_lobby(self, u, gid):
        if not u:
            return 401, {"error": "sign in first"}
        rec = self.store.get_game(gid)
        if not rec:
            return 404, {"error": "no such game"}
        if rec["meta"]["status"] == "lobby" and self._full_and_auto(rec["meta"]):
            self._start_if_full(gid)                       # the engine was away when the last seat was taken
            rec = self.store.get_game(gid)
        out = self._summary(rec, u) | {"settings": rec["meta"]["settings"], "description": rec["meta"].get("description", "")}
        if rec["meta"]["status"] == "lobby":
            out["records"] = self._seat_records(rec["meta"])
            out["asked"] = self._invited(rec["meta"], u["name"])        # to come
            if rec["meta"]["creator"] == u["name"]:
                out["invited"] = [{"name": n, "display": self.display_of(n)} for n in rec["meta"].get("invited", [])]
        if rec["meta"]["status"] == "lobby" and rec["meta"]["settings"].get("deadline_minutes"):
            out["here"] = self._here_count(rec["meta"], _now())
        if rec["meta"]["status"] != "lobby" and out["can_manage"]:
            out["left"] = self._who_left(self._game(gid))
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
            if m["visibility"] == "invite" and not by_code and not self._invited(m, u["name"]):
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
            self._clear_notices(u["name"], gid, "invited")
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
        with self.lock:
            self._drop(gid, rec["meta"]["status"] != "lobby")
        self.log("game_deleted", game=gid, by=u["name"])
        self.refill_games()
        return 200, {"ok": True}

    # -- AWS events (aws/handlers.py) -------------------------------------------------------------------------
    def ttl_removed(self, pk: str, record: dict) -> None:
        """DynamoDB's TTL deleted an item (its old image's record): do what has to follow."""
        kind, _, key = pk.partition("#")
        if kind == "game":                    # an unstarted or long-finished game: its body and chat go too
            self._drop(key, record.get("status") != "lobby")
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
                        self._drop(rec["id"])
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

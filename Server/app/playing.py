"""Games that are being played. The game engine runs them (engine.py), and the page talks to it directly. Housekeeping starts and
ends games, knows who sits where, keeps the time limits, and tells people what happened.

A game's record: `meta` (lobby data; "steps": how much of what happened has been told here) and `body`: {"map": its own map, "theme",
"table": where it stands, as the engine last said (`do_sync` in Plugin/starfall/play.py), "numbers": {seat: number of its pass}}.

The engine tells us when it is somebody else's turn (`engine_news`). News can be late or come twice, so `_update` always asks the
engine where the game stands and what happened since the last time, and saves both together: nothing is told twice.
"""
from __future__ import annotations

import copy
import secrets
import time

from board import gamemap, identity, settings as board
from board.settings import AI_LEVELS, Settings, people_win

from . import retention, tutorial
from .engine import EngineError
from .storage import ConflictError

TRIES = 6
KEEP_OLD = 30 * 86400
GONE = {"error": "no such game, or it has not started"}


def _now() -> float:
    return time.time()


def _seat_no(pid: str) -> int:
    return int(pid[1:]) - 1


class Playing:
    """Mixed into Service: needs self.store, self.engine, self.lock, self.log and the other parts."""

    # -- a game's record -------------------------------------------------------------------------------------------
    def _game(self, gid: str) -> dict:
        """The record of a game that has started; KeyError if there is none."""
        rec = self.store.get_game(gid)
        if not rec or rec["meta"]["status"] == "lobby":
            raise KeyError(gid)
        if "state" in rec["body"]:
            rec = self._hand_over_old(rec)
        return rec

    @staticmethod
    def _user_of(m: dict, pid: str | None) -> str | None:
        """The user in a seat; None for a computer player."""
        return m["seats"][_seat_no(pid)].get("user") if pid and pid.startswith("p") else None

    def _hand_over_old(self, rec: dict) -> dict:
        """A game from before the engine ran them: the engine takes it over as it stands, once."""
        gid, m, old = rec["id"], rec["meta"], rec["body"]
        before = copy.deepcopy(rec)
        state = old["state"] | {"players": [p | {"user_id": bool(p["user_id"]), "name": p["id"]} for p in old["state"]["players"]]}
        self.engine.new(gid, state["settings"]["scenario"], [], {"adopt": {
            "state": state, "map": old.get("map"), "ready": m.get("ready", []), **{k: old.get(k) or {} for k in ("pending", "prod_pending", "history")}}})
        rec["body"] = {k: old[k] for k in ("map", "theme") if old.get(k)}
        m["steps"] = 1                                     # what happened before is told already
        self._read(rec)
        self.store.keep_old_game(before, _now() + KEEP_OLD)
        try:
            self.store.put_game(rec, expect_version=rec["version"])
        except ConflictError:                              # somebody else just did the same
            return self.store.get_game(gid)
        self.log("game_handed_over", game=gid, turn=m["turn"])
        return self.store.get_game(gid)

    def put_back_old(self) -> dict:
        """For going back to the server from before the engine: the games it began stand again where the engine took them over. What was
        played since is lost, and games begun since are only named: that server cannot play them."""
        back, new = [], []
        for g in self.store.list_games():
            if g["meta"]["status"] == "lobby":
                continue
            old, now = self.store.old_game(g["id"]), self.store.get_game(g["id"])
            if "state" in now["body"]:
                continue
            if old:
                self.store.put_game({**old, "meta": old["meta"] | {"timer_at": now["meta"].get("timer_at")}}, expect_version=now["version"])
            (back if old else new).append(g["id"])
        self.log("games_put_back", games=back, not_playable=new)
        return {"back": back, "not_playable": new}

    def _read(self, rec: dict) -> list[dict]:
        """Ask the engine where the game stands, and note it in the record. Returns what happened since the last time."""
        m, gid = rec["meta"], rec["id"]
        news = self.engine.events(gid, m.get("steps", 0))
        table = self.engine.do(gid, "sync")["sync"]        # (after the events: it may know more than they do, never less)
        was = m.get("turn"), m.get("phase")
        rec["body"] |= {"table": table, "numbers": {s: x["number"] for s, x in news["seats"].items()}}
        m.update(steps=news["steps"], turn=table["turn"], phase=table["phase"], waiting=table["waiting"], ready=table["ready"])
        if table["phase"] == "finished":
            m["status"] = "finished"
            m.setdefault("finished", _now())               # kept FINISHED_DAYS from here
            m["deadline"] = None
        elif was != (m["turn"], m["phase"]):               # everybody gets the full time for a new turn
            if was[0] not in (None, m["turn"]):
                m["last_turn_at"] = _now()
            limit = Settings.from_dict(m["settings"]).turn_seconds()
            m["deadline"] = _now() + limit if limit else None
        return news["events"]

    def _update(self, gid: str, change=None) -> dict:
        """Bring the record up to date with the engine, and tell people what happened. `change(rec)`: something of ours to save with it."""
        for left in range(TRIES - 1, -1, -1):
            rec = self._game(gid)
            events = self._read(rec)
            self._keep_records(rec, events)
            if change:
                change(rec)
            try:
                self.store.put_game(rec, expect_version=rec["version"])
                break
            except ConflictError:
                if not left:
                    raise
        self._publish(gid, rec, events)
        return rec

    def engine_news(self, given: str | None, body: dict):
        """The engine says that a game has moved on."""
        if not self.engine or not self.engine.is_engine(given):
            return 403, {"error": "only the game engine may do this"}
        with self.lock:
            try:
                self._update(str(body.get("id", "")))
            except KeyError:                               # deleted, or just being started: nothing to tell
                pass
        return 200, {"ok": True}

    def _drop(self, gid: str, started: bool = True) -> None:
        """Delete a game and all about it, here and at the engine. The engine first: if it cannot be reached, nothing is lost and we can try again."""
        rec = self.store.get_game(gid)
        if started:
            self.engine.delete(gid)
        if rec and rec["meta"]["status"] == "lobby":
            self._invitations_over(gid, rec["meta"], False)
        self._forget_records(rec)
        self.store.delete_game(gid)
        self.store.delete_chat_of(gid)

    # -- starting ----------------------------------------------------------------------------------------------------
    def start(self, u, gid, empty: str = "ai"):
        """Start a game. Empty human seats become balanced AI seats (`empty="ai"`) or are dropped (`"drop"`)."""
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["creator"] != u["name"] and not (not u.get("disabled") and "admin" in u.get("roles", [])):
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
            settings.win_conditions = people_win(settings.win_conditions, sum(bool(s.get("user")) for s in seats))
            if settings.turns is None and not settings.win_conditions and not settings.capture_the_flag:
                return 200, {"ok": False, "errors": ["with one person this game would never end: it has no turn limit, and its only way to win is the last human standing. Wait until somebody joins."]}
            map_dict = rec["body"].get("map") or gamemap.load_dict(settings.map_id)
            self._give_entries(m, seats, len(map_dict["entries"]))
            settings.entries = [s["entry"] for s in seats]
            try:
                self._begin(gid, settings, seats, {"map": map_dict})
            except (ValueError, EngineError) as e:
                if isinstance(e, EngineError) and e.status != 422:
                    raise
                return 200, {"ok": False, "errors": e.problems if isinstance(e, EngineError) else [str(e)]}
            m.update(seats=seats, status="running", started=_now(), settings=settings.to_dict(), steps=0)
            rec["body"]["map"] = map_dict
            self._read(rec)
            self.store.put_game(rec, expect_version=rec["version"])
            self._game_started(gid, m)
            self._invitations_over(gid, m, True)
        self.log("game_started", game=gid, by=u["name"], seats=len(seats))
        self.refill_games()
        return 200, {"ok": True}

    @staticmethod
    def _give_entries(m: dict, seats: list[dict], n: int) -> None:
        """An entry point for every seat that has none."""
        every, taken = list(range(1, n + 1)), {s["entry"] for s in seats if s.get("entry")}
        if m.get("side_choice") == "random":
            free = list(every)
            secrets.SystemRandom().shuffle(free)
            for s in seats:
                s["entry"] = free.pop()
            return
        free = [e for e in board.default_entries(n, len(seats)) + every if e not in taken]
        for s in seats:
            if not s.get("entry"):
                s["entry"] = free[0]
                free = [e for e in free if e != s["entry"]]

    def _begin(self, gid: str, settings: Settings, seats: list[dict], options: dict, seed: str | None = None) -> None:
        """Have the engine start the game. It gets no user names: people are seats to it."""
        looks = identity.assign(settings, [{"race": s.get("race"), "name": s.get("human_name"), "color": s.get("human_color")} for s in seats])
        given = []
        for i, (s, look) in enumerate(zip(seats, looks)):
            level = None if s.get("user") else secrets.choice(AI_LEVELS) if s["ai_level"] == "random" else s["ai_level"]
            given.append({"name": f"AI {i + 1} ({level})" if level else f"Player {i + 1}", "entry": s["entry"], "ai": level, "human": not level, **look})
        self.engine.new(gid, settings.scenario, given, {"settings": settings.to_dict(), **options}, seed)

    # -- what the page asks of housekeeping during play -----------------------------------------------------------------
    def play(self, u, gid, action: str, body: dict, query: dict | None = None):
        """game (what the page shows of the game besides the engine's view, and the pass for the engine), theme, resign, label,
        tutorial_next, end_turn (a lesson's: its steps are checked first) and force_turn. Everything else goes to the engine."""
        if not u:
            return 401, {"error": "sign in first"}
        with self.lock:
            try:
                rec = self._game(gid)
                if self._resolve_overdue(gid):
                    rec = self._game(gid)
            except KeyError:
                return 404, GONE
            m = rec["meta"]
            pid = self._pid_of(m, u["name"])
            if pid is None:
                return 403, {"error": "you have no seat in this game"}
            if action == "game":
                q = query or {}
                if m["status"] == "running" and q.get("turn") and (q["turn"], q.get("phase", m["phase"])) != (str(m["turn"]), m["phase"]):
                    rec = self._update(gid)                # the page has seen more than we have
                self._clear_notices(u["name"], gid, "your_turn")
                return 200, self._for_page(u, rec, pid)
            if action == "theme":                          # the game's own copy of a creator's theme (item 11)
                return 200, {"theme": rec["body"].get("theme")}
            me = rec["body"]["table"]["seats"][pid]
            if me["status"] != "active" or me["ai"] or me["left"] or m["status"] != "running":
                return 200, {"ok": False, "errors": ["you are no longer playing in this game"]}
            match action:
                case "resign":
                    if body.get("confirm") is not True:
                        return 200, {"ok": False, "errors": ["confirm resigning"]}
                    self._leaves(gid, pid, "resigned")
                    return 200, {"ok": True}
                case "label":
                    err, lab = identity.label(body.get("name"), body.get("color"))
                    if err:
                        return 200, {"ok": False, "errors": [err]}
                    return self._done(gid, self.engine.do(gid, "label", seat=pid, other=str(body.get("player", "")), label=lab))
                case "tutorial_next":
                    return self._tutorial_next(rec, pid, str(body.get("step", "")))
                case "end_turn" if m.get("tutorial"):
                    return self._tutorial_turn(rec, pid)
                case "force_turn":
                    if not (self.dev and self._may_manage(u, m)):
                        return 403, {"error": "only the creator, on a dev server"}
                    if m["phase"] == "opening":
                        return 200, {"ok": False, "errors": ["make your opening purchase first"]}
                    before = m["turn"]
                    self.engine.do(gid, "force")
                    now = self._update(gid)["meta"]
                    return 200, {"ok": True, "turn": now["turn"], "phase": now["phase"], "resolved": now["turn"] - before, "auto_skipped": max(0, now["turn"] - before - 1), "waiting": []}
            return 404, {"error": "Starfall has a new version. Reload this page to go on; nothing is lost."}   # (pages from before the engine ask us to play)

    def _done(self, gid: str, answer: dict):
        """Pass on the plugin's answer; the record follows if it did something."""
        if not answer["ok"]:
            return 200, {"ok": False, "errors": answer["errors"]}
        self._update(gid)
        return 200, {"ok": True}

    @staticmethod
    def _may_manage(u, m: dict) -> bool:
        return m["creator"] == u["name"] or not u.get("disabled") and "admin" in u.get("roles", [])

    def _for_page(self, u, rec: dict, pid: str) -> dict:
        m, gid, s = rec["meta"], rec["id"], Settings.from_dict(rec["meta"]["settings"])
        out = {"id": gid, "name": m["name"], "turn": m["turn"], "phase": m["phase"], "deadline": m.get("deadline"), "status": m["status"],
               "can_force": bool(self.dev and self._may_manage(u, m)), "kicked_policy": s.kicked_policy, "settings": s.to_dict(),
               "map": self._map_summary(m), "art_set": self._look(m), "notices": self.notice_count(u), "chat_unread": self.chat_unread(u, gid, pid),
               "options": {"expanded_tech": s.expanded_tech, "shared_research": s.shared_research, "disasters": s.disasters, "bioweapons": s.bioweapons, "capture_the_flag": s.capture_the_flag, "optional_rules": list(s.optional_rules)}}
        if m["status"] == "finished":                      # who was who is told at the end
            out["people"] = {f"p{i + 1}": {"user": x.get("user"), "display": self.display_of(x.get("user"))} for i, x in enumerate(m["seats"])}
        if m.get("tutorial"):
            lid = m["tutorial"].get("lesson")
            out["tutorial"] = {"step": m["tutorial"]["step"], "steps": tutorial.steps(lid), "lesson": lid or tutorial.DEFAULT, "name": tutorial.lesson(lid)["name"]}
        return {"game": out, "seat": pid, "pass": self.engine.seat_pass(gid, pid, rec["body"]["numbers"][pid])}

    # -- people who leave and come back -----------------------------------------------------------------------------------
    def _leaves(self, gid: str, pid: str, how: str, change=None) -> dict:
        self.engine.do(gid, "leave", seat=pid, how=how)
        self.log("player_left", game=gid, player=pid, how=how)
        return self._update(gid, change)

    def readmit(self, u, gid, player: str):
        """The creator lets a kicked or resigned player back in (while they have rejoins left)."""
        with self.lock:
            try:
                rec = self._game(gid)
            except KeyError:
                return 404, GONE
            m = rec["meta"]
            if not self._may_manage(u, m):
                return 403, {"error": "only the creator can let a player back in"}
            if player not in rec["body"]["table"]["seats"]:
                return 404, {"error": "no such player"}
            st, out = self._done(gid, self.engine.do(gid, "rejoin", seat=player))
        if out["ok"]:
            self.log("player_back", game=gid, player=player, by=u["name"])
        return st, out

    def _who_left(self, rec: dict) -> list[dict]:
        """For the creator: who left, and why they cannot be let back in, if so."""
        out = []
        for pid, s in rec["body"]["table"]["seats"].items():
            if s["left"]:
                user = self._user_of(rec["meta"], pid)
                out.append({"player": pid, "user": user, "display": self.display_of(user), "how": s["left"], "turn": s["left_turn"], "rejoin": s["no_way_back"]})
        return out

    def admin_end_game(self, u, gid: str):
        """An admin ends a running game now; it is scored as it stands."""
        if not u or u.get("disabled") or "admin" not in u.get("roles", []):
            return 403, {"error": "admin only"}
        with self.lock:
            try:
                rec = self._game(gid)
            except KeyError:
                return 404, GONE
            if rec["meta"]["status"] == "finished":
                return 200, {"ok": False, "errors": ["the game is already over"]}
            self.engine.do(gid, "finish", reason="admin")
            self._update(gid)
        self.log("game_ended_by_admin", game=gid, by=u["name"])
        return 200, {"ok": True}

    # -- time limits --------------------------------------------------------------------------------------------------------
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
                if self._resolve_overdue(rec["id"], now):
                    done.append(rec["id"])
        return done

    def deadline_job(self, gid: str) -> bool:
        """A game's EventBridge Scheduler job fired: play its overdue turn, if it still is."""
        with self.lock:
            try:
                return self._resolve_overdue(gid)
            except KeyError:
                return False

    def _resolve_overdue(self, gid: str, now: float | None = None) -> bool:
        """End a turn whose time limit has passed (call with the lock held). Whoever could act and did not end their
        turn is kicked (with the game's policy) or, if the game says so, skipped: their turn is played as if they had
        ended it without orders. The engine is told which turn we mean, so a late call cannot hurt the next one. Also run when a
        player looks at the game, so real-time games do not wait for the minute tick. Returns whether anything was overdue."""
        m = self._game(gid)["meta"]
        if m["status"] != "running" or not m.get("deadline") or m["deadline"] > (now or _now()):
            return False
        self.engine.do(gid, "overdue", turn=m["turn"], phase=m["phase"])
        self._update(gid)
        self.log("turn_overdue", game=gid, turn=m["turn"])
        return True

    # -- lessons (ToDo 8) ------------------------------------------------------------------------------------------------------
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
                self._drop(old["id"])
            gid = secrets.token_hex(4)
            settings = Settings(turns=sc["settings"]["turns"], scenario=sc["settings"]["scenario"],
                                entries=list(sc["settings"]["entries"]), opening_purchase=False, shared_research=True)
            me, ai_ = sc["me"], sc["ai"]
            seats = [{"kind": "invite", "user": u["name"], "invite": u["name"], "ai_level": None, "entry": settings.entries[0],
                      "race": me["race"], "human_name": me["name"], "human_color": me["color"]},
                     {"kind": "ai", "user": None, "invite": None, "ai_level": ai_["ai_level"], "entry": settings.entries[1],
                      "race": ai_["race"], "human_name": None, "human_color": None}]
            self._begin(gid, settings, seats, {"setup": sc.get("setup") or {}, "quiet": True, "turn": sc.get("start_turn", 1)}, sc["seed"])
            rec = {"id": gid, "body": {}, "meta": {
                "name": f"Tutorial: {sc['name']}", "creator": u["name"], "created": _now(), "status": "running", "visibility": "invite",
                "side_choice": "pick", "art_set": "any", "settings": settings.to_dict(), "seats": seats, "turn": None, "deadline": None,
                "waiting": [], "ready": [], "phase": None, "started": _now(), "steps": 0, "tutorial": {"step": 0, "lesson": sc["id"]}}}
            self._read(rec)
            self.store.put_game(rec)
        self.log("tutorial_started", game=gid, by=u["name"], lesson=sc["id"], restart=bool(old))
        return 200, {"ok": True, "id": gid}

    def _step_done(self, gid: str) -> None:
        def change(rec):
            rec["meta"]["tutorial"]["step"] += 1
        self._update(gid, change)

    def _tutorial_next(self, rec: dict, pid: str, step_id: str):
        t, gid = rec["meta"].get("tutorial"), rec["id"]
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
            err = tutorial.check(step, self.engine.do(gid, "look", seat=pid))
            if err:
                return 200, {"ok": False, "errors": [err]}
        self._step_done(gid)
        return 200, {"ok": True, "step": t["step"] + 1}

    def _tutorial_turn(self, rec: dict, pid: str):
        """End turn in a lesson: only if the steps of this turn have been done."""
        t, gid = rec["meta"]["tutorial"], rec["id"]
        errs = tutorial.at_end_turn(t.get("lesson"), t["step"], self.engine.do(gid, "look", seat=pid))
        if errs:
            return 200, {"ok": False, "errors": errs}
        out = self.engine.do(gid, "end_turn", seat=pid)
        st = tutorial.steps(t.get("lesson"))
        if out["ok"] and out["resolved"] and t["step"] < len(st) and st[t["step"]]["do"] == "end_turn":
            self._step_done(gid)
        else:
            self._update(gid)
        return 200, {k: v for k, v in out.items() if k != "sync"}

    # -- cleaning up -----------------------------------------------------------------------------------------------------------------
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
                    self._drop(rec["id"], rec["meta"]["status"] != "lobby")
                    gone.append(rec["id"])
                    self.log("lobby_expired" if rec["meta"]["status"] == "lobby" else "finished_expired", game=rec["id"])
        return gone

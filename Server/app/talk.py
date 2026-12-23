"""Announcements and game chat (ToDo round 28).

Announcements (R28-1, R28-2):
- Personal notices, written automatically: a game you are in started or ended, you were removed for missing a
  deadline, you were let back in, your empire was eliminated, and "turn N is ready" (one per game, replaced each turn
  and cleared when you open the game).
- System notices, written by an admin, with an optional start and end time; shown to every signed-in user in that
  window until they dismiss it.

Game chat (R28-3 to R28-6):
- One channel per game. Every player reads it; a sender appears as the reader sees them ("Unknown 2" in gray until
  met). Private messages go to a player you have met; only the two of you see them.
- Events are posted to the channel: game started, a player removed or resigned, let back in, eliminated, game over.
  Each line is dated by turn. An unmet player reads as "an unknown empire".
- Comments: plain text, at most 500 characters, at most 10 a minute. Players who left can read but not post. The
  creator and admins can remove a comment; each player can mute another for themselves.
- Delivered by the game page's regular check (no WebSockets); unread counts on the Chat panel and the lobby.
"""
from __future__ import annotations

import time

from engine import identity

CHAT_MAX = 500
CHAT_PER_MINUTE = 10
NOTICE_MAX = 1000
CHAT_EVENTS = ("game_started", "player_left", "player_back", "player_eliminated", "game_over")


def _now() -> float:
    return time.time()


def _has(u, role):
    return bool(u) and not u.get("disabled") and role in u.get("roles", [])


def disaster_text(e: dict) -> str:
    """One line for the owner's announcement."""
    where = f"{e['star']}" + (f" planet {e['planet'] + 1}" if "planet" in e else "")
    k = e.get("kind")
    if k == "plague":
        how = {"ships": "brought by ships", "returned": "came back"}.get(e.get("how"), "broke out")
        return f"a level {e['level']} plague {how} at {where}; it lasts {e['turns']} turn(s)."
    if k == "flare":
        return f"a massive solar flare struck {where}."
    what = "meteor" if k == "meteor" else "asteroid"
    if e.get("stopped_by"):
        return f"an {what} impact at {where} was stopped by the {e['stopped_by']}." if k == "asteroid" else \
            f"a {what} impact at {where} was stopped by the {e['stopped_by']}."
    return f"{'a' if k == 'meteor' else 'an'} {what} impact at {where} killed {e.get('killed', 0)} million."


def game_over_text(reason: str | None, turn: int | None, winners: list[str] | None = None) -> str:
    """Why the game ended, and who won (`winners`: names)."""
    why = {"turns": f"the last turn ({turn}) has been played", "victory": "a way to win was reached",
           "last_human": "one human player is left", "admin": "an admin ended it"}.get(reason,
                                                                                   "too few human players are left")
    if not winners:
        return why + "; nobody won"
    return why + "; " + (f"{winners[0]} won" if len(winners) == 1 else " and ".join(winners) + " share the win")


class Talk:
    """Mixed into Service: needs self.store, self.log, self._run, self._pid_of."""

    # -- personal notices --------------------------------------------------------------------------------
    def _notify(self, user: str | None, kind: str, gid: str | None, text: str, replace: bool = False):
        if not user:
            return
        if replace:
            for n in self.store.list_notices(user):
                if n.get("kind") == kind and n.get("game") == gid:
                    self.store.delete_notice(n["id"])
        self.store.add_notice({"user": user, "kind": kind, "game": gid, "text": text, "time": _now()})

    def _clear_notices(self, user: str, gid: str, kind: str):
        for n in self.store.list_notices(user):
            if n.get("kind") == kind and n.get("game") == gid:
                self.store.delete_notice(n["id"])

    @staticmethod
    def _active(n: dict, now: float) -> bool:
        return (not n.get("start") or n["start"] <= now) and (not n.get("end") or n["end"] > now)

    def notices(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        now, gone = _now(), set(u.get("dismissed_system", []))
        system = [n for n in self.store.list_system_notices() if self._active(n, now) and n["id"] not in gone]
        return 200, {"notices": self.store.list_notices(u["name"]), "system": system}

    def notice_count(self, u) -> int:
        _, out = self.notices(u)
        return len(out.get("notices", [])) + len(out.get("system", []))

    def dismiss(self, u, nid=None, system_id=None):
        if not u:
            return 401, {"error": "sign in first"}
        if nid is not None:
            mine = {n["id"]: n for n in self.store.list_notices(u["name"])}
            if int(nid) not in mine:
                return 404, {"error": "no such notice"}
            self.store.delete_notice(int(nid))
            if mine[int(nid)].get("kind") == "admin_message":
                self._message_read(mine[int(nid)])
        if system_id is not None:
            have = {n["id"] for n in self.store.list_system_notices()}
            ids = [i for i in u.get("dismissed_system", []) if i in have]   # forget notices that are gone
            if int(system_id) in have and int(system_id) not in ids:
                ids.append(int(system_id))
            u["dismissed_system"] = ids
            self.store.put_user(u)
        return 200, {"ok": True}

    # -- system notices (admin) ----------------------------------------------------------------------------
    def admin_announcements(self, u):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        now = _now()
        return 200, {"announcements": [dict(n, active=self._active(n, now)) for n in self.store.list_system_notices()]}

    def admin_add_announcement(self, u, text: str, start=None, end=None):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        text = str(text or "").strip()
        if not text:
            return 200, {"ok": False, "errors": ["write the announcement first"]}
        if len(text) > NOTICE_MAX:
            return 200, {"ok": False, "errors": [f"at most {NOTICE_MAX} characters"]}
        try:
            start = float(start) if start not in (None, "") else None
            end = float(end) if end not in (None, "") else None
        except (TypeError, ValueError):
            return 200, {"ok": False, "errors": ["start and end must be times"]}
        if start and end and end <= start:
            return 200, {"ok": False, "errors": ["the end must be after the start"]}
        nid = self.store.add_system_notice({"text": text, "start": start, "end": end, "by": u["name"], "time": _now()})
        self.log("announcement_added", by=u["name"], id=nid)
        return 200, {"ok": True, "id": nid}

    def admin_delete_announcement(self, u, nid):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        self.store.delete_system_notice(int(nid))
        self.log("announcement_deleted", by=u["name"], id=nid)
        return 200, {"ok": True}

    # -- game events into chat and notices ------------------------------------------------------------------
    def _game_started(self, gid: str, run, m: dict):
        self.store.add_chat(gid, {"kind": "event", "what": "game_started", "turn": run.game.turn, "time": _now()})
        for p in run.game.players:
            self._notify(p.user_id, "game_started", gid, f"{m['name']} has started.")

    def _publish(self, gid: str, run, m: dict):
        """Turn the events recorded since the last save into chat lines and notices."""
        events, run.new_events = run.new_events, []
        g, name, turned = run.game, m["name"], False
        def user(pid):
            return g.player(pid).user_id if pid else None
        for e in events:
            t = e.get("type")
            if t == "turn_end":
                turned = True
            if t == "disaster" and e.get("owner") or t == "disaster" and e.get("kind") == "flare":
                for pid in ([e["owner"]] if e.get("owner") else sorted({x["owner"] for x in e.get("colonies", [])})):
                    if pid != "neutral":
                        self._notify(user(pid), "disaster", gid, f"{name}: {disaster_text(e)}")
            if t not in CHAT_EVENTS:
                continue
            winners = [identity.real(g.player(w))["name"] for w in e.get("winners") or []]   # all revealed at the end
            self.store.add_chat(gid, {"kind": "event", "what": t, "turn": e.get("turn", g.turn), "time": _now(),
                                      "player": e.get("player"), "how": e.get("how"), "policy": e.get("policy"),
                                      "reason": e.get("reason"), "winners": winners})
            if t == "player_left" and e.get("how") == "kicked":
                self._notify(user(e["player"]), "kicked", gid,
                             f"{name}: you were removed for missing the turn {e.get('turn')} deadline.")
            elif t == "player_back":
                self._notify(user(e["player"]), "back", gid, f"{name}: you were let back in.")
            elif t == "player_eliminated":
                self._notify(user(e["player"]), "eliminated", gid,
                             f"{name}: your empire was eliminated on turn {e.get('turn')}.")
            elif t == "game_over":
                for p in g.players:
                    self._notify(p.user_id, "game_over", gid,
                                 f"{name} is over: {game_over_text(e.get('reason'), e.get('turn'), winners)}.")
                    if p.user_id:
                        self._clear_notices(p.user_id, gid, "your_turn")
        if turned and g.phase != "finished":
            for pid in m.get("waiting", []):
                self._notify(user(pid), "your_turn", gid, f"{name}: turn {g.turn} is ready for your orders.",
                             replace=True)

    # -- chat -----------------------------------------------------------------------------------------------
    def _names(self, game, pid: str | None) -> dict:
        if pid:
            return {r["id"]: r for r in identity.seen_by(game, pid)}
        out = {}                                       # a creator or admin without a seat: real names
        for p in game.players:
            r = identity.real(p)
            out[p.id] = {"id": p.id, "side_name": r["name"], "color": r["color"], "met": True}
        return out

    @staticmethod
    def _visible(msgs: list[dict], pid: str | None, muted: list[str]) -> list[dict]:
        out = []
        for x in msgs:
            if x["kind"] == "comment":
                if x.get("to") and pid not in (x["from"], x["to"]):
                    continue
                if x["from"] in muted and x["from"] != pid:
                    continue
            out.append(x)
        return out

    @staticmethod
    def _event_text(x: dict, names: dict, pid: str | None) -> str:
        w, q = x["what"], x.get("player")
        if w == "game_started":
            return "The game started."
        if w == "game_over":
            return f"The game is over: {game_over_text(x.get('reason'), x.get('turn'), x.get('winners'))}."
        me = q == pid
        known = me or (q in names and names[q]["met"])
        nm = names[q]["side_name"] if known and not me else None
        if w == "player_left":
            if me:
                return "You resigned." if x.get("how") == "resigned" else "You were removed for missing the deadline."
            if not known:
                return "An unknown empire left the game."
            what = "resigned" if x.get("how") == "resigned" else "was removed for missing the deadline"
            then = {"ai": "an AI now plays their empire", "freeze": "their empire is frozen",
                    "remove": "their empire is gone"}.get(x.get("policy"), "")
            return f"{nm} {what}" + (f"; {then}." if then else ".")
        if w == "player_back":
            return "You are back in the game." if me else f"{nm} is back in the game." if known \
                else "An unknown empire came back to the game."
        if w == "player_eliminated":
            return "Your empire was eliminated." if me else f"{nm} was eliminated." if known \
                else "An unknown empire was eliminated."
        return w

    def _render(self, x: dict, names: dict, pid: str | None) -> dict:
        def who(q):
            r = names.get(q, {"side_name": "?", "color": identity.GRAY, "met": False})
            return {"id": q, "name": "You" if q == pid else r["side_name"], "color": r["color"], "met": r["met"],
                    "me": q == pid}
        out = {"id": x["id"], "turn": x.get("turn"), "kind": x["kind"]}
        if x["kind"] == "comment":
            out |= {"from": who(x["from"]), "to": who(x["to"]) if x.get("to") else None,
                    "text": None if x.get("deleted") else x["text"], "deleted": bool(x.get("deleted"))}
        else:
            out |= {"text": self._event_text(x, names, pid), "what": x["what"]}
        return out

    def chat_unread(self, u, gid: str, pid: str | None, msgs: list[dict] | None = None) -> int:
        msgs = self.store.list_chat(gid) if msgs is None else msgs
        read = u.get("chat_read", {}).get(gid, 0)
        muted = u.get("muted", {}).get(gid, [])
        return sum(1 for x in self._visible(msgs, pid, muted)
                   if x["id"] > read and not (x["kind"] == "comment" and x["from"] == pid))

    def _chat_ctx(self, u, gid):
        run, m = self._run(gid)
        pid = self._pid_of(m, u["name"])
        mod = m["creator"] == u["name"] or _has(u, "admin")
        if pid is None and not mod:
            raise PermissionError
        return run, m, pid, mod

    def chat(self, u, gid: str, action: str, body: dict, query: dict | None = None):
        """Chat calls: chat (read; ?after=<id>&mark=1), chat_post, chat_delete, chat_mute."""
        if not u:
            return 401, {"error": "sign in first"}
        with self.lock:
            try:
                run, m, pid, mod = self._chat_ctx(u, gid)
            except KeyError:
                return 404, {"error": "no such game, or it has not started"}
            except PermissionError:
                return 403, {"error": "you have no seat in this game"}
            g = run.game
            msgs = self.store.list_chat(gid)
            if action == "chat":
                q = query or {}
                after = int(q.get("after") or 0)
                muted = u.get("muted", {}).get(gid, [])
                names = self._names(g, pid)
                vis = self._visible(msgs, pid, muted)
                unread = self.chat_unread(u, gid, pid, msgs)
                if q.get("mark") and vis:
                    reads = u.setdefault("chat_read", {})
                    if vis[-1]["id"] > reads.get(gid, 0):
                        reads[gid] = vis[-1]["id"]
                        self.store.put_user(u)
                        unread = 0
                me = g.player(pid) if pid else None
                return 200, {
                    "messages": [self._render(x, names, pid) for x in vis if x["id"] > after],
                    "unread": unread, "can_moderate": mod, "muted": muted,
                    "can_post": bool(me and me.status == "active" and not me.left and not me.is_ai),
                    "private_to": [{"id": q_, "name": names[q_]["side_name"], "color": names[q_]["color"]}
                                   for q_ in (me.met if me else []) if q_ in names],
                    "max": CHAT_MAX}
            if action == "chat_post":
                me = g.player(pid) if pid else None
                if not me or me.status != "active" or me.left or me.is_ai:
                    return 200, {"ok": False, "errors": ["you can read the chat but no longer post"]}
                text = str(body.get("text", "")).strip()
                if not text:
                    return 200, {"ok": False, "errors": ["write something first"]}
                if len(text) > CHAT_MAX:
                    return 200, {"ok": False, "errors": [f"at most {CHAT_MAX} characters"]}
                now = _now()
                recent = sum(1 for x in msgs if x["kind"] == "comment" and x["from"] == pid and x["time"] > now - 60)
                if recent >= CHAT_PER_MINUTE:
                    return 200, {"ok": False, "errors": [f"at most {CHAT_PER_MINUTE} comments a minute; wait a little"]}
                to = body.get("to") or None
                if to is not None and (to == pid or to not in me.met):
                    return 200, {"ok": False, "errors": ["private messages go to a player you have met"]}
                mid = self.store.add_chat(gid, {"kind": "comment", "from": pid, "to": to, "text": text,
                                                "turn": g.turn, "time": now, "user": u["name"]})
                self.log("chat_post", game=gid, player=pid, private=bool(to), chars=len(text))
                return 200, {"ok": True, "id": mid}
            if action == "chat_delete":
                if not mod:
                    return 403, {"error": "only the creator or an admin can remove a comment"}
                x = next((x for x in msgs if x["id"] == int(body.get("id", 0))), None)
                if not x or x["kind"] != "comment":
                    return 404, {"error": "no such comment"}
                x["deleted"], x["deleted_by"] = True, u["name"]
                self.store.put_chat(x)
                self.log("chat_deleted", game=gid, id=x["id"], by=u["name"])
                return 200, {"ok": True}
            if action == "chat_mute":
                other = body.get("player")
                if not pid or other == pid or other not in [p.id for p in g.players]:
                    return 200, {"ok": False, "errors": ["no such player"]}
                mutes = u.setdefault("muted", {}).setdefault(gid, [])
                if body.get("on", True) and other not in mutes:
                    mutes.append(other)
                elif not body.get("on", True) and other in mutes:
                    mutes.remove(other)
                self.store.put_user(u)
                return 200, {"ok": True, "muted": mutes}
            return 404, {"error": "unknown action"}

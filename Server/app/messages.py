"""Messages from the admins to one user: an answer to their feedback, a message, or a warning.

The user sees it at the top of every page, from "the admins", until they press "Got it". The admins keep a list of what
was sent, by whom, and when it was read; it goes when the user's account is deleted. The user finds theirs again on the
Messages page. One way: players answer with Feedback.

Mixed into Service: needs self.store, self.log, self.display_of.
"""
from __future__ import annotations

import time

KINDS = ("message", "reply", "warning")
MAX_CHARS = 2000


class Messages:
    def admin_send_message(self, u, body: dict):
        if not (u and "admin" in u.get("roles", []) and not u.get("disabled")):
            return 403, {"error": "admin only"}
        text, kind = str(body.get("text") or "").strip(), body.get("kind", "message")
        if not text:
            return 200, {"ok": False, "errors": ["write something first"]}
        if len(text) > MAX_CHARS:
            return 200, {"ok": False, "errors": [f"at most {MAX_CHARS} characters"]}
        if kind not in KINDS:
            return 200, {"ok": False, "errors": ["unknown kind of message"]}
        fb = None
        if body.get("feedback") is not None:             # an answer goes to whoever sent the feedback
            fb = next((f for f in self.store.list_feedback() if f["id"] == int(body["feedback"])), None)
            if not fb:
                return 404, {"error": "no such feedback"}
        to = self.store.get_user(fb["user"] if fb else str(body.get("to") or ""))
        if not to or to.get("guest") or to.get("system"):
            return 200, {"ok": False, "errors": ["no such user (the account may have been deleted)"]}
        mid = self._send_message(to["name"], u["name"], kind, text, fb["text"][:200] if fb else None)
        if fb:
            self.store.put_feedback(fb | {"replied": time.time(), "done": bool(fb.get("done") or body.get("done"))})
        self.log("admin_message", by=u["name"], to=to["name"], kind=kind)
        return 200, {"ok": True, "id": mid}

    def _send_message(self, to: str, by: str, kind: str, text: str, about: str | None = None) -> int:
        now = time.time()
        mid = self.store.add_message({"to": to, "by": by, "kind": kind, "text": text, "about": about, "time": now, "read": None})
        self.store.add_notice({"user": to, "kind": "admin_message", "game": None, "text": text, "time": now, "message": mid,
                               "warning": kind == "warning", "about": about})
        return mid

    def _withdraw_message(self, to: str, mid: int) -> None:
        """Take it off the user's screen if they have not read it; the admins' list keeps it."""
        for n in self.store.list_notices(to):
            if n.get("message") == mid:
                self.store.delete_notice(n["id"])

    def admin_messages(self, u):
        if not (u and "admin" in u.get("roles", []) and not u.get("disabled")):
            return 403, {"error": "admin only"}
        return 200, {"messages": self.store.list_messages()}

    def my_messages(self, u):
        """For the player's Messages page: what the admins wrote to them, read or not, and the current announcements,
        dismissed or not. A reminder withdrawn before it was read is left out, and never which admin wrote."""
        if not u:
            return 401, {"error": "sign in first"}
        waiting = {n.get("message") for n in self.store.list_notices(u["name"])}
        mine = [{k: m.get(k) for k in ("id", "kind", "text", "about", "time", "read")} for m in self.store.list_messages()
                if m["to"] == u["name"] and (m.get("read") or m["id"] in waiting)]
        now, gone = time.time(), set(u.get("dismissed_system", []))
        news = [{"id": n["id"], "text": n["text"], "time": n.get("start") or n["time"], "end": n.get("end"), "dismissed": n["id"] in gone}
                for n in self.store.list_system_notices() if self._active(n, now)]
        return 200, {"messages": mine, "announcements": news}

    def _message_read(self, notice: dict) -> None:
        for m in self.store.list_messages():
            if m["id"] == notice.get("message") and not m.get("read"):
                self.store.put_message(m | {"read": time.time()})

    def _forget_messages(self, name: str, former: str) -> None:
        """An account is deleted: messages to it go; ones it sent as an admin stay under "former player"."""
        for m in self.store.list_messages():
            if m["to"] == name:
                self.store.delete_message(m["id"])
            elif m["by"] == name:
                self.store.put_message(m | {"by": former})

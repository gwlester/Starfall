"""A game's description: Markdown its creator writes, until the game starts. The server keeps the text as it was typed;
the page formats it (`Client/src/lib/markdown.ts`), without links, pictures or HTML.

Mixed into Service: needs self.store, self.lock, self.log, self._notify.
"""
from __future__ import annotations

import re

MOST = 2048                         # characters; a new line is one
FIRST = 140                         # how much of it the list of games shows
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")       # (and what turns the direction of the text around it)


def clean(text) -> str:
    return CONTROL.sub("", str(text or "").replace("\r\n", "\n").replace("\r", "\n")).strip("\n").rstrip()


def first_line(text: str) -> str:
    """The first line that says something, without its Markdown."""
    for line in (text or "").split("\n"):
        s = re.sub(r"^\s*(?:#{1,6}\s+|>\s?|[-*+]\s+|\d{1,9}[.)]\s+)*", "", line)
        s = re.sub(r"\\([\\*_~#>+.()|-])|\*+|~~|(?<!\w)_+|_+(?!\w)", lambda m: m.group(1) or "", s.replace("|", " "))
        s = " ".join(s.split())
        if re.search(r"\w", s):
            return s if len(s) <= FIRST else s[:FIRST].rstrip() + "…"
    return ""


class Describe:
    def set_description(self, u, gid: str, text):
        """The creator writes it until the game starts. An admin may remove it (only that), also later."""
        if not isinstance(text, str):
            return 200, {"ok": False, "errors": ["the description must be text"]}
        text = clean(text)
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m, admin = rec["meta"], not u.get("disabled") and "admin" in u.get("roles", [])
            mine = m["creator"] == u["name"]
            if not mine and not (admin and not text):
                return 403, {"error": "only the creator can change the description"}
            if m["status"] != "lobby" and not (admin and not text):
                return 200, {"ok": False, "errors": ["the game has started: its description can no longer be changed"]}
            if len(text) > MOST:
                return 200, {"ok": False, "errors": [f"the description has {len(text)} characters; at most {MOST}"]}
            if text == m.get("description", ""):
                return 200, {"ok": True}
            m["description"] = text
            self.store.put_game(rec, expect_version=rec["version"])
        if mine:
            for name in sorted({s["user"] for s in m["seats"] if s.get("user")} - {u["name"]}):
                self._notify(name, "description", gid, f"The creator of '{m['name']}' {'changed' if text else 'removed'} its description.", replace=True)
        else:
            self._notify(m["creator"], "description", gid, f"An admin removed the description of your game '{m['name']}'.", replace=True)
        self.log("description", game=gid, by=u["name"], chars=len(text))
        return 200, {"ok": True}

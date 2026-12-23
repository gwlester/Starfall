"""Creators' themes (ToDo item 11): their own looks for their games, besides the four built-in art sets.

Like creator star maps (app/maps.py): a theme is private until its creator offers it to everyone; an admin then
approves it (public) or turns it down with a note. A private theme can be used only in its creator's own
invitation-only games (players are AI or invited). Saving runs `themecheck` (errors stop it; dropped parts are
warnings). Changing a public or offered theme makes it private again. A game keeps its own copy of its theme.

A game's `art_set` is a built-in set id ("minimal" ...), "theme:<id>", or "any": the creator asked for no particular
look, so each player sees their own. A look the creator did pick is what every player sees in that game.

Mixed into Service: needs self.store, self.log, self._notify, self.display_of.
"""
from __future__ import annotations

import secrets
import time

from . import themecheck

MAX_THEMES = 20                   # per creator
BUILTIN = themecheck.BASES


def _has(u, role):
    return bool(u) and not u.get("disabled") and role in u.get("roles", [])


class Themes:
    def _theme_may_see(self, u, rec: dict) -> bool:
        return rec["status"] == "public" or (u and rec.get("owner") == u["name"]) or _has(u, "admin")

    def themes_for(self, u) -> list[dict]:
        """The themes `u` may pick for a game: public ones and their own (private flagged)."""
        out = []
        for r in self.store.list_themes():
            if r["status"] == "public" or r.get("owner") == (u or {}).get("name"):
                out.append({"id": f"theme:{r['id']}", "name": r["name"], "private": r["status"] != "public",
                            "author": self.display_of(r.get("owner")) or r.get("author", "")})
        return sorted(out, key=lambda r: r["name"].lower())

    def theme_for_game(self, u, art_set: str, visibility: str) -> tuple[str | None, str, dict | None]:
        """(error, art_set, theme copy) for a new game. A built-in set has no copy."""
        if not art_set or art_set == "any" or art_set in BUILTIN:
            return None, art_set or "any", None
        if not art_set.startswith("theme:"):
            return "unknown look", "minimal", None
        rec = self.store.get_theme(art_set[6:])
        if not rec or not self._theme_may_see(u, rec):
            return "no such theme", "minimal", None
        if rec["status"] != "public" and visibility != "invite":
            return "a private theme can be used only in a game by invitation (players are AI or invited)", "minimal", None
        return None, art_set, rec["theme"]

    def themes_list(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        mine, public = [], []
        for rec in self.store.list_themes():
            rec["author_display"] = self.display_of(rec.get("owner")) or rec.get("author", "")
            if rec.get("owner") == u["name"]:
                mine.append(rec)
            elif rec["status"] == "public":
                public.append(rec)
        key = lambda r: r["name"].lower()   # noqa: E731
        return 200, {"mine": sorted(mine, key=key), "public": sorted(public, key=key), "can_make": _has(u, "creator"),
                     "fonts": list(themecheck.FONTS), "font_stacks": themecheck.FONTS, "pictures": list(themecheck.PICTURES),
                     "bases": list(BUILTIN)}

    def theme_get(self, u, tid: str):
        rec = self.store.get_theme(tid)
        if not rec or not self._theme_may_see(u, rec):
            return 404, {"error": "no such theme"}
        return 200, {k: v for k, v in rec.items() if k != "theme"} | {"theme": rec["theme"]}

    def theme_check(self, u, body: dict):
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make themes"}
        return 200, themecheck.check(body.get("theme"))

    def theme_save(self, u, body: dict):
        """Create (no id) or change one of your own themes. Every check must pass."""
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make themes"}
        if err := self.check_making(u, "themes"):
            return 200, {"ok": False, "errors": [err], "subscription": True}
        tid = str(body.get("id") or "")
        old = None
        if tid:
            old = self.store.get_theme(tid)
            if not old or old.get("owner") != u["name"]:
                return 404, {"error": "no such theme of yours"}
        elif sum(1 for r in self.store.list_themes() if r.get("owner") == u["name"]) >= MAX_THEMES:
            return 200, {"ok": False, "errors": [f"at most {MAX_THEMES} themes each: delete one first"]}
        res = themecheck.check(body.get("theme"))
        if not res["ok"]:
            return 200, {"ok": False, "errors": res["errors"], "warnings": res["warnings"]}
        tid = tid or "t" + secrets.token_hex(4)
        t = res["theme"] | {"id": tid, "author": res["theme"].get("author") or self.display_of(u["name"])}
        now = time.time()
        rec = {"id": tid, "owner": u["name"], "name": t["name"], "author": t["author"], "status": "private",
               "description": t["description"], "base": t["base"], "pictures": len(t["pictures"]),
               "created": old["created"] if old else now, "updated": now, "note": None, "theme": t}
        self.store.put_theme(rec)
        self.log("theme_saved", theme=tid, by=u["name"], pictures=len(t["pictures"]))
        return 200, {"ok": True, "id": tid, "theme": t, "warnings": res["warnings"],
                     "was_public": bool(old and old["status"] in ("public", "pending"))}

    def theme_delete(self, u, tid: str):
        rec = self.store.get_theme(tid)
        if not rec or (rec.get("owner") != (u or {}).get("name") and not _has(u, "admin")):
            return 404, {"error": "no such theme of yours"}
        self.store.delete_theme(tid)
        self.log("theme_deleted", theme=tid, by=u["name"])
        return 200, {"ok": True}

    def theme_share(self, u, tid: str, public: bool):
        """Offer your theme to everyone (it waits for an admin), or take it back to private."""
        rec = self.store.get_theme(tid)
        if not rec or rec.get("owner") != (u or {}).get("name"):
            return 404, {"error": "no such theme of yours"}
        if public and (err := self.check_making(u, "themes")):
            return 200, {"ok": False, "errors": [err], "subscription": True}
        rec["status"] = "pending" if public else "private"
        rec["note"] = None
        self.store.put_theme(rec)
        return 200, {"ok": True, "status": rec["status"]}

    # -- review (admin) -------------------------------------------------------------------------------------
    def admin_themes(self, u):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        rows = [r | {"author_display": self.display_of(r.get("owner"))} for r in self.store.list_themes()]
        return 200, {"pending": [r for r in rows if r["status"] == "pending"],
                     "public": [r for r in rows if r["status"] == "public"]}

    def admin_review_theme(self, u, tid: str, approve: bool, note: str = ""):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        rec = self.store.get_theme(tid)
        if not rec:
            return 404, {"error": "no such theme"}
        note = str(note or "").strip()[:300]
        rec["status"] = "public" if approve else "rejected"
        rec["note"] = note or None
        self.store.put_theme(rec)
        what = "is now public" if approve else "was not approved"
        self._notify(rec["owner"], "theme_review", None, f"Your theme '{rec['name']}' {what}." + (f" {note}" if note else ""))
        self.log("theme_reviewed", theme=tid, by=u["name"], approve=bool(approve))
        return 200, {"ok": True, "status": rec["status"]}

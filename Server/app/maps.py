"""Star maps of game creators (ToDo item 9, decisions R42).

A creator's map is private until they offer it to everyone; an admin then approves it (public) or turns it down
(rejected, with a note). Private maps can be used only in the creator's own invitation-only games (players are AI or
invited). The built-in maps (files in Server/data/maps) are public. Saving runs every check (`engine.mapcheck`):
errors stop the save, warnings do not. Changing a public or offered map makes it private again (it needs another
review). Games keep their own copy of their map, so changing or deleting one never touches a game.

Mixed into Service: needs self.store, self.log, self._notify, self.display_of.
"""
from __future__ import annotations

import random
import secrets
import time

from engine import gamemap, mapcheck, mapgen

STATUSES = ("private", "pending", "public", "rejected")
MAX_MAPS = 50                     # per creator


def _has(u, role):
    return bool(u) and not u.get("disabled") and role in u.get("roles", [])


class Maps:
    # -- what a user may see and use ------------------------------------------------------------------------
    def _builtin_maps(self) -> list[dict]:
        out = []
        for mid in gamemap.builtin_ids():
            d = gamemap.load_dict(mid)
            out.append({"id": mid, "name": d["name"], "owner": None, "author": d.get("author", ""),
                        "status": "public", "builtin": True, "max_players": d["max_players"],
                        "stars": len(d["stars"]), "description": d.get("description", "")})
        return out

    def _map_record(self, mid: str) -> dict | None:
        """{summary..., "map": dict} for a built-in or stored map."""
        if mid in gamemap.builtin_ids():
            d = gamemap.load_dict(mid)
            return next(m for m in self._builtin_maps() if m["id"] == mid) | {"map": d}
        return self.store.get_map(mid) if mid else None

    def _may_see(self, u, rec: dict) -> bool:
        return rec["status"] == "public" or (u and rec.get("owner") == u["name"]) or _has(u, "admin")

    def map_for_game(self, u, mid: str, visibility: str) -> tuple[str | None, dict | None]:
        """(error, map dict) for a new game of `u` on map `mid`."""
        rec = self._map_record(mid)
        if not rec or not self._may_see(u, rec):
            return "no such map", None
        if rec["status"] != "public" and visibility != "invite":
            return "a private map can be used only in a game by invitation (players are AI or invited)", None
        return None, rec["map"]

    @staticmethod
    def _summary_of(rec: dict) -> dict:
        return {k: v for k, v in rec.items() if k != "map"}

    def maps_list(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        mine, public = [], list(self._builtin_maps())
        for rec in self.store.list_maps():
            if rec.get("owner") == u["name"]:
                mine.append(rec)
            elif rec["status"] == "public":
                public.append(rec)
        for r in mine + public:
            r["author_display"] = self.display_of(r["owner"]) if r.get("owner") else r.get("author", "")
        return 200, {"mine": sorted(mine, key=lambda r: r["name"].lower()),
                     "public": sorted(public, key=lambda r: (not r.get("builtin"), r["name"].lower())),
                     "can_make": _has(u, "creator")}

    def map_get(self, u, mid: str):
        rec = self._map_record(mid)
        if not rec or not self._may_see(u, rec):
            return 404, {"error": "no such map"}
        return 200, self._summary_of(rec) | {"map": rec["map"], "check": mapcheck.check(rec["map"], builtin=bool(rec.get("builtin")))}

    # -- making maps ----------------------------------------------------------------------------------------
    def map_check(self, u, body: dict):
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make maps"}
        return 200, mapcheck.check(body.get("map"))

    def map_generate(self, u, body: dict):
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make maps"}
        try:
            n, players = int(body.get("stars", 54)), int(body.get("max_players", 4))
            m = mapgen.generate(n, players, seed=body.get("seed") or secrets.token_hex(4), auto=bool(body.get("auto", True)),
                                name=str(body.get("name") or "").strip()[:40])
        except (TypeError, ValueError) as e:
            return 200, {"ok": False, "errors": [str(e)]}
        m["author"] = self.display_of(u["name"])
        return 200, {"ok": True, "map": m, "check": mapcheck.check(m)}

    def map_autopick(self, u, body: dict):
        """Let the generator pick some of: entries (evenly along the perimeter), home stars, the guarded star,
        clouds; for any map being edited."""
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make maps"}
        m, errs = mapcheck.clean(body.get("map"))
        if errs:
            return 200, {"ok": False, "errors": errs}
        what = set(body.get("what") or ["entries", "homes", "guarded"])
        rnd = random.Random(str(body.get("seed") or secrets.token_hex(4)))
        pts = [(s["x"], s["y"]) for s in m["stars"]]
        if len(pts) < 3:
            return 200, {"ok": False, "errors": ["the map needs stars first"]}
        if "entries" in what:
            if not 2 <= m["max_players"] <= mapcheck.MAX_PLAYERS:
                return 200, {"ok": False, "errors": [f"max_players: 2 to {mapcheck.MAX_PLAYERS}"]}
            m["entries"] = [{"x": x, "y": y} for x, y in mapgen.pick_entries(pts, m["max_players"], rnd)]
        ents = [(e["x"], e["y"]) for e in m["entries"]]
        if "homes" in what and ents:
            m["home_stars"] = mapgen.pick_homes(m["stars"], ents)
        if "guarded" in what:
            m["guarded"] = mapgen.pick_guarded(m["stars"], m["home_stars"])
        if "clouds" in what:
            m["clouds"] = mapgen.make_clouds(rnd, m["stars"], ents, max(1, round(len(pts) / 7)))
        return 200, {"ok": True, "map": m, "check": mapcheck.check(m)}

    def map_save(self, u, body: dict):
        """Create (no id) or change one of your own maps. Every check must pass."""
        if not _has(u, "creator"):
            return 403, {"error": "you need the creator role to make maps"}
        mid = str(body.get("id") or "")
        old = None
        if mid:
            old = self.store.get_map(mid)
            if not old or old.get("owner") != u["name"]:
                return 404, {"error": "no such map of yours"}
        elif sum(1 for r in self.store.list_maps() if r.get("owner") == u["name"]) >= MAX_MAPS:
            return 200, {"ok": False, "errors": [f"at most {MAX_MAPS} maps each: delete one first"]}
        res = mapcheck.check(body.get("map"))
        if not res["ok"]:
            return 200, {"ok": False, "errors": res["errors"], "warnings": res["warnings"]}
        mid = mid or "m" + secrets.token_hex(4)
        m = res["map"] | {"id": mid, "author": res["map"].get("author") or self.display_of(u["name"])}
        now = time.time()
        rec = {"id": mid, "owner": u["name"], "name": m["name"], "author": m["author"], "status": "private",
               "max_players": m["max_players"], "stars": len(m["stars"]), "description": m["description"],
               "created": old["created"] if old else now, "updated": now, "note": None, "map": m}
        self.store.put_map(rec)
        self.log("map_saved", map=mid, by=u["name"], stars=len(m["stars"]))
        return 200, {"ok": True, "id": mid, "warnings": res["warnings"],
                     "was_public": bool(old and old["status"] in ("public", "pending"))}

    def map_delete(self, u, mid: str):
        rec = self.store.get_map(mid)
        if not rec or (rec.get("owner") != (u or {}).get("name") and not _has(u, "admin")):
            return 404, {"error": "no such map of yours"}
        self.store.delete_map(mid)
        self.log("map_deleted", map=mid, by=u["name"])
        return 200, {"ok": True}

    def map_share(self, u, mid: str, public: bool):
        """Offer your map to everyone (it waits for an admin), or take it back to private."""
        rec = self.store.get_map(mid)
        if not rec or rec.get("owner") != (u or {}).get("name"):
            return 404, {"error": "no such map of yours"}
        rec["status"] = "pending" if public else "private"
        rec["note"] = None
        self.store.put_map(rec)
        return 200, {"ok": True, "status": rec["status"]}

    # -- review (admin) -------------------------------------------------------------------------------------
    def admin_maps(self, u):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        rows = [r | {"author_display": self.display_of(r.get("owner"))} for r in self.store.list_maps()]
        return 200, {"pending": [r for r in rows if r["status"] == "pending"],
                     "public": [r for r in rows if r["status"] == "public"]}

    def admin_review_map(self, u, mid: str, approve: bool, note: str = ""):
        if not _has(u, "admin"):
            return 403, {"error": "admin only"}
        rec = self.store.get_map(mid)
        if not rec:
            return 404, {"error": "no such map"}
        note = str(note or "").strip()[:300]
        if approve:
            res = mapcheck.check(rec["map"])
            if not res["ok"]:
                return 200, {"ok": False, "errors": res["errors"]}
        rec["status"] = "public" if approve else "rejected"
        rec["note"] = note or None
        self.store.put_map(rec)
        what = "is now public" if approve else "was not approved"
        self._notify(rec["owner"], "map_review", None, f"Your map '{rec['name']}' {what}." + (f" {note}" if note else ""))
        self.log("map_reviewed", map=mid, by=u["name"], approve=bool(approve))
        return 200, {"ok": True, "status": rec["status"]}

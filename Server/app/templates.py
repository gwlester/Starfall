"""Creating a game from another one, or from a template: settings a creator keeps under a name.

Both are what the create page would send (`create_game`), for it to fill itself in with; nothing is created here, and what is sent in the end is
checked as always. A random map is not kept, only how many stars it had: each game gets a new one.

Mixed into Service: needs self.store, self.log, self.display_of.
"""
from __future__ import annotations

import json
import time

from .accounts import FORMER
from . import invites

MOST = 30                           # templates of one user
LARGEST = 16000                     # characters of JSON
FORM = ("description", "creator_plays", "side_choice", "visibility", "art_set", "auto_start", "seats", "settings", "random_stars")


def asked(seats: list[dict]) -> list[dict]:
    """The seats as they were asked for: once a game has started, every seat has an entry point and all the empty ones are computer players."""
    return [{k: s[k] for k in ("kind", "invite", "ai_level", "entry", "race") if s.get(k) is not None} for s in seats]


class Templates:
    def copy_of(self, u, gid: str):
        """What to create a game like this one with. Its creator gets the players too: those invited, and those who came by themselves."""
        if not u:
            return 401, {"error": "sign in first"}
        rec = self.store.get_game(gid)
        if not rec or rec["meta"].get("tutorial"):
            return 404, {"error": "no such game"}
        m, mine = rec["meta"], rec["meta"]["creator"] == u["name"]
        seats = [dict(s) for s in m.get("asked") or [{"kind": "ai" if s["kind"] == "ai" else "open", "ai_level": s.get("ai_level")} | ({"kind": "invite", "invite": s["invite"]} if s.get("invite") else {}) for s in m["seats"]]]
        for s in seats:
            if s["kind"] == "invite" and (not mine or s.get("invite") in (None, FORMER)):
                s.pop("invite", None)
                s["kind"] = "open"
        settings = {k: v for k, v in m["settings"].items() if k not in ("entries", "map_id", "random_map", "terran_goal")}
        stars = m.get("map", {}).get("stars") if str(m["settings"].get("map_id", "")).startswith("random-") else None
        out = {"name": f"{m['name'][:53]} (copy)" if not m["name"].endswith(" (copy)") else m["name"], "description": m.get("description", ""),
               "creator_plays": any(s.get("user") == m["creator"] for s in m["seats"]), "side_choice": m.get("side_choice", "pick"), "visibility": m["visibility"],
               "art_set": self._look(m), "auto_start": bool(m.get("auto_start")), "seats": seats, "random_stars": stars,
               "settings": settings | {"map_id": None if stars else m["settings"].get("map_id", "original")}}
        if mine:
            kept = {s.get("invite") for s in seats}
            came = [s["user"] for s in m["seats"] if s.get("user")]
            out["invited"] = [{"name": n, "display": self.display_of(n)} for n in dict.fromkeys(m.get("invited", []) + came)
                              if n not in kept | {u["name"], FORMER} and self._may_be_invited(self.store.get_user(n))][:invites.MOST]
        return 200, {"form": out}

    def templates(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        return 200, {"templates": sorted(self.store.list_templates(u["name"]), key=lambda t: t["name"].lower())}

    def save_template(self, u, name, form, was=None):
        """Kept under its name; saving it again replaces it. `was`: the template that this one takes the place of, perhaps under a new name
        (which no other may have); without a form only the name changes. Who is invited is not kept: a seat for one user becomes an open one."""
        if "creator" not in u.get("roles", []):
            return 403, {"error": "you need the creator role to keep templates"}
        name = " ".join(str(name or "").split())[:60]
        if not name:
            return 200, {"ok": False, "errors": ["give the template a name"]}
        mine = {t["name"].lower(): t for t in self.store.list_templates(u["name"])}
        old = " ".join(str(was).split()).lower() if was is not None else None
        if old is not None and old not in mine:
            return 200, {"ok": False, "errors": ["that template is gone: it was deleted or has another name"]}
        if old is not None and old != name.lower() and name.lower() in mine:
            return 200, {"ok": False, "errors": [f"you already have a template called '{mine[name.lower()]['name']}'"]}
        when = time.time()
        if form is None and old is not None:
            form, when = mine[old]["form"], mine[old]["time"]
        if not isinstance(form, dict) or not isinstance(form.get("settings"), dict) or not isinstance(form.get("seats"), list) or not all(isinstance(s, dict) for s in form["seats"]):
            return 200, {"ok": False, "errors": ["these are not a game's settings"]}
        form = {k: form[k] for k in FORM if k in form}
        form["settings"] = {k: v for k, v in form["settings"].items() if k not in ("random_map", "terran_goal")}
        form["seats"] = [{k: v for k, v in s.items() if k != "invite"} | ({"kind": "open"} if s.get("kind") == "invite" else {}) for s in form["seats"]]
        if len(json.dumps(form)) > LARGEST:
            return 200, {"ok": False, "errors": ["that is too much for a template"]}
        if len(mine.keys() - {name.lower(), old}) >= MOST:
            return 200, {"ok": False, "errors": [f"at most {MOST} templates; delete one first"]}
        self.store.put_template(u["name"], name.lower(), {"name": name, "form": form, "time": when})
        if old not in (None, name.lower()):
            self.store.delete_template(u["name"], old)
        self.log("template_saved", user=u["name"])
        return self._templates_now(u)

    def delete_template(self, u, name):
        self.store.delete_template(u["name"], " ".join(str(name or "").split()).lower())
        return self._templates_now(u)

    def _templates_now(self, u):
        return 200, {"ok": True} | self.templates(u)[1]

"""The optional rules of a game: which go together, and changing them while nobody but the creator has taken a seat.

Mixed into Service: needs self.store, self.lock, self.log.
"""
from __future__ import annotations

from board import gamemap, rules
from board.settings import WIN_CONDITIONS, Settings, endless


def problems(s: Settings, map_dict: dict, people: int) -> list[str]:
    """What is wrong with a game's optional rules, with its map, its ways to win and so many seats for people."""
    out = []
    for c in s.win_conditions:
        need = WIN_CONDITIONS.get(c, {}).get("requires")
        if need and need not in s.optional_rules:
            out.append(f"{WIN_CONDITIONS[c]['name'].split(' (')[0]}: needs optional rule {need[0]}")
    by_id = {r["id"]: r for r in rules.optional_rules()["rules"]}
    for rid in s.optional_rules:                            # a sub-option (e.g. A's groups of 5) needs its rule on
        parent = by_id.get(rid, {}).get("parent")
        if parent and parent != "H_victory" and parent not in s.optional_rules:
            out.append(f"{by_id[rid]['name']}: needs {by_id[parent]['name']}")
    if why := endless(s, people):
        out.append(why)
    if ("H2_draconis_guards" in s.optional_rules or "guarded_system" in s.win_conditions) and not map_dict.get("guarded"):
        out.append("this map has no guarded star (optional rule H2)")
    return out


class GameRules:
    def set_rules(self, u, gid: str, wanted, shared_research):
        """The creator changes them until the game starts, as long as no other player has joined: those joined for the rules they saw."""
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["creator"] != u["name"]:
                return 403, {"error": "only the creator can change the optional rules"}
            if m["status"] != "lobby":
                return 200, {"ok": False, "errors": ["the game has started: its rules can no longer be changed"]}
            if any(s.get("user") and s["user"] != m["creator"] for s in m["seats"]):
                return 200, {"ok": False, "errors": ["another player has joined: the rules can no longer be changed"]}
            known = [r["id"] for r in rules.optional_rules()["rules"]]
            if not isinstance(wanted, list) or not all(isinstance(r, str) and r in known for r in wanted) or not isinstance(shared_research, bool):
                return 200, {"ok": False, "errors": ["unknown optional rule"]}
            s = Settings.from_dict(m["settings"])
            s.optional_rules, s.shared_research = [r for r in known if r in wanted], shared_research
            map_dict = rec["body"].get("map") or gamemap.load_dict(m["settings"].get("map_id", "original"))
            if errors := problems(s, map_dict, sum(x["kind"] != "ai" for x in m["seats"])):
                return 200, {"ok": False, "errors": errors}
            m["settings"] |= {"optional_rules": s.optional_rules, "shared_research": s.shared_research}
            self.store.put_game(rec, expect_version=rec["version"])
        self.log("rules_changed", game=gid, by=u["name"], rules=s.optional_rules)
        return 200, {"ok": True}

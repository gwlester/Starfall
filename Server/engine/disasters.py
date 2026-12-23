"""Random disasters (planned item 5; decisions R36 and R39). A creation option: off, rare, normal or often.

Each turn, at the end of the turn, every colony may be struck (normal: about 1 in 60 a turn):
- meteor impact (common): kills 2 million and destroys 1 factory; a planet shield stops it, and each missile base has
  a 1-in-3 chance to stop it;
- plague (levels 1-5, higher less likely): kills (1 + level) million a turn for max(1, 1 + level - medicine) turns;
  each Medicine level makes it a fifth less likely (level 5: never);
- massive solar flare (rare, the whole star): unshielded colonies there lose a quarter of their people, ships there
  lose 1 in 6;
- asteroid impact (rare): half the people, factories and bases; a shield halves the damage, and each advanced (or mega)
  missile base has a 1-in-3 chance to stop it.

Plague spreads by ships: a fleet that leaves a plague star while the plague lasts carries it, once; at its next star
with colonies, each colony of the fleet's owner catches it 1 in 2, each other colony 1 in 10. A colony the plague
empties is abandoned; whoever settles that planet within 8 turns risks it coming back within 4 turns of landing (the
same player 1 in 2, another 1 in 20).

The owner and players with ships at that star hear of it.
"""
from __future__ import annotations

from .gamemap import GameMap
from .state import Game

FREQUENCIES = ("off", "rare", "normal", "often")
ODDS = {"rare": 120, "normal": 60, "often": 30}          # 1 in N per colony per turn
MIX = (("meteor", 45), ("plague", 30), ("flare", 15), ("asteroid", 10))
MEDICINE = ("sanitation", "vaccines", "antivirals", "gene_therapy", "nanomedicine")
PLAGUE_WEIGHTS = (5, 4, 3, 2, 1)                        # levels 1..5
RETURN_WINDOW = 8                                        # turns after the plague emptied a planet
RETURN_WITHIN = 4                                        # turns after landing


def on(game: Game) -> bool:
    return getattr(game.settings, "disasters", "off") in ODDS


def medicine(game: Game, pid: str) -> int:
    techs = set(game.player(pid).techs)
    return max([i + 1 for i, t in enumerate(MEDICINE) if t in techs] or [0])


def plague_length(level: int, med: int) -> int:
    return max(1, 1 + level - med)


def _hearers(game: Game, star: str, owner: str | None) -> list[str]:
    out = {owner} if owner else set()
    out |= {f.owner for f in game.fleets.values() if f.at == star}
    return sorted(p for p in out if p and p != "neutral")


def _site(star: str, idx: int) -> str:
    return f"{star}#{idx}"


def _resists(game: Game, pid: str, purpose: str) -> bool:
    """Medicine: each level makes a plague a fifth less likely."""
    med = medicine(game, pid)
    return med >= 5 or (med > 0 and game.rng.roll(5, purpose + " (medicine)") <= med)


def _infect(game: Game, system, idx: int, level: int, how: str, purpose: str) -> dict | None:
    c = system.planets[idx].colony
    if c is None or c.plague:
        return None
    if _resists(game, c.owner, purpose):
        return None
    c.plague = {"level": level, "left": plague_length(level, medicine(game, c.owner))}
    return {"type": "disaster", "kind": "plague", "how": how, "star": system.name, "planet": idx, "owner": c.owner,
            "level": level, "turns": c.plague["left"], "participants": _hearers(game, system.name, c.owner)}


def end_of_turn(game: Game, gmap: GameMap) -> list[dict]:
    if not on(game):
        return []
    events: list[dict] = []
    t = game.turn
    plague_at = game.extras.get("at_plague", {})               # fleet id -> [star, level], from the end of last turn

    # 1. ships that left a plague star carry it; carriers arriving at a star with colonies pass it on (once)
    for fid, (star, level) in sorted(plague_at.items()):
        f = game.fleets.get(fid)
        if f is not None and f.at != star:
            f.plague = max(f.plague, level)
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if not f.plague or f.at is None:
            continue
        s = game.systems.get(f.at)
        cols = [i for i, pl in enumerate(s.planets or []) if pl.colony] if s else []
        if not cols or (f.id in plague_at and plague_at[f.id][0] == f.at):
            continue
        for i in cols:
            c = s.planets[i].colony
            odds = 2 if c.owner == f.owner else 10
            if game.rng.roll(odds, f"plague spread {f.id} {s.name} {i} t{t}") == 1:
                ev = _infect(game, s, i, f.plague, "ships", f"plague spread {s.name} {i} t{t}")
                if ev:
                    events.append(ev)
        f.plague = 0

    # 2. plague coming back to a resettled planet
    sites = game.extras.setdefault("plague_sites", {})
    for s in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(s.planets or []):
            c = pl.colony
            if c and c.plague_due and c.plague_due["turn"] <= t:
                due, c.plague_due = c.plague_due, None
                ev = _infect(game, s, i, due["level"], "returned", f"plague return {s.name} {i} t{t}")
                if ev:
                    events.append(ev)

    # 3. new disasters
    flared: set[str] = set()
    n = ODDS[game.settings.disasters]
    for s in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(s.planets or []):
            c = pl.colony
            if c is None or c.owner == "neutral":
                continue
            purpose = f"disaster {s.name} {i} t{t}"
            if game.rng.roll(n, purpose) != 1:
                continue
            r, kind = game.rng.roll(100, purpose + " kind"), None
            for k, w in MIX:
                if r <= w:
                    kind = k
                    break
                r -= w
            if kind == "plague":
                r = game.rng.roll(sum(PLAGUE_WEIGHTS), purpose + " level")
                level = 1
                for lv, w in enumerate(PLAGUE_WEIGHTS, start=1):
                    if r <= w:
                        level = lv
                        break
                    r -= w
                ev = _infect(game, s, i, level, "outbreak", purpose)
                if ev:
                    events.append(ev)
            elif kind == "meteor":
                events.append(_meteor(game, s, i, purpose))
            elif kind == "asteroid":
                events.append(_asteroid(game, s, i, purpose))
            elif kind == "flare" and s.name not in flared:
                flared.add(s.name)
                events.append(_flare(game, s, purpose))

    # 4. plague takes its toll
    for s in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(s.planets or []):
            c = pl.colony
            if c is None or not c.plague:
                continue
            level = c.plague["level"]
            killed = min(c.population, 1 + level)
            c.population -= killed
            c.plague["left"] -= 1
            ev = {"type": "plague", "star": s.name, "planet": i, "owner": c.owner, "level": level, "killed": killed,
                  "population": c.population, "left": c.plague["left"], "participants": _hearers(game, s.name, c.owner)}
            events.append(ev)
            if c.population <= 0:
                pl.colony = None
                sites[_site(s.name, i)] = {"owner": c.owner, "turn": t, "level": level}
                events.append({"type": "colony_abandoned", "participants": [c.owner], "star": s.name, "planet": i,
                               "cause": "plague"})
            elif c.plague["left"] <= 0:
                c.plague = None
                ev["cured"] = True

    # 5. who is at a plague star now (they carry it if they leave)
    at: dict[str, list] = {}
    for s in game.systems.values():
        lv = max([pl.colony.plague["level"] for pl in (s.planets or []) if pl.colony and pl.colony.plague] or [0])
        if lv:
            for f in game.fleets.values():
                if f.at == s.name:
                    at[f.id] = [s.name, lv]
    game.extras["at_plague"] = at

    # 6. settlers landing on a planet the plague emptied lately
    for key in [k for k, v in sites.items() if t - v["turn"] > RETURN_WINDOW]:
        del sites[key]
    for key, site in sorted(sites.items()):
        star, idx = key.rsplit("#", 1)
        s = game.systems.get(star)
        c = s.planets[int(idx)].colony if s and s.planets else None
        if c is None or c.founded_turn != t or site["turn"] == t:
            continue
        del sites[key]
        odds = 2 if c.owner == site["owner"] else 20
        if game.rng.roll(odds, f"plague return {key} t{t}") == 1:
            c.plague_due = {"level": site["level"], "turn": t + game.rng.roll(RETURN_WITHIN, f"plague return when {key}")}
    return events


def _meteor(game: Game, s, i: int, purpose: str) -> dict:
    c = s.planets[i].colony
    ev = {"type": "disaster", "kind": "meteor", "star": s.name, "planet": i, "owner": c.owner,
          "participants": _hearers(game, s.name, c.owner)}
    bases = c.missile_bases + c.adv_missile_bases + c.mega_missile_bases
    if c.shield:
        ev["stopped_by"] = "shield"
    elif any(game.rng.roll(3, f"{purpose} base {k}") == 1 for k in range(bases)):
        ev["stopped_by"] = "missile bases"
    else:
        ev["killed"] = min(2, c.population - 1) if c.population > 1 else 0
        ev["factories"] = min(1, c.factories)
        c.population -= ev["killed"]
        c.factories -= ev["factories"]
    return ev


def _asteroid(game: Game, s, i: int, purpose: str) -> dict:
    c = s.planets[i].colony
    ev = {"type": "disaster", "kind": "asteroid", "star": s.name, "planet": i, "owner": c.owner,
          "participants": _hearers(game, s.name, c.owner)}
    if any(game.rng.roll(3, f"{purpose} adv base {k}") == 1 for k in range(c.adv_missile_bases + c.mega_missile_bases)):
        ev["stopped_by"] = "advanced missile bases"
        return ev
    div = 4 if c.shield else 2
    ev["shield_halved"] = bool(c.shield)
    ev["killed"] = min(c.population - 1, -(-c.population // div)) if c.population > 1 else 0
    ev["factories"] = c.factories // div
    ev["bases"] = c.missile_bases // div + c.adv_missile_bases // div + c.mega_missile_bases // div
    c.population -= ev["killed"]
    c.factories -= ev["factories"]
    c.missile_bases -= c.missile_bases // div
    c.adv_missile_bases -= c.adv_missile_bases // div
    c.mega_missile_bases -= c.mega_missile_bases // div
    return ev


def _flare(game: Game, s, purpose: str) -> dict:
    owners = sorted({pl.colony.owner for pl in (s.planets or []) if pl.colony})
    ev = {"type": "disaster", "kind": "flare", "star": s.name, "colonies": [], "ships": {},
          "participants": sorted(set(_hearers(game, s.name, None)) | {o for o in owners if o != "neutral"})}
    for i, pl in enumerate(s.planets or []):
        c = pl.colony
        if c is None or c.shield:
            continue
        lost = min(c.population - 1, -(-c.population // 4)) if c.population > 1 else 0
        c.population -= lost
        ev["colonies"].append({"planet": i, "owner": c.owner, "killed": lost})
    for f in sorted([f for f in game.fleets.values() if f.at == s.name], key=lambda f: f.id):
        for t in sorted(f.ships):
            gone = sum(1 for k in range(f.ships[t]) if game.rng.roll(6, f"{purpose} {f.id} {t} {k}") == 1)
            if gone:
                f.ships[t] -= gone
                ev["ships"].setdefault(f.owner, {})
                ev["ships"][f.owner][t] = ev["ships"][f.owner].get(t, 0) + gone
                if not f.ships[t]:
                    del f.ships[t]
        if not f.ships:
            del game.fleets[f.id]
    return ev

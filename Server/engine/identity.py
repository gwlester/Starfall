"""Who players are and how each player sees the others (ToDo R19-3 and "Humans choose how they appear").

- A seat is one of the four races or a Human (several seats may share a race: `assign`). A race is called by its race name and drawn in its race color. A Human
  picks their own name and color, which may not be a race's name or color, nor gray, and must differ clearly from the
  other players' colors. Humans have no rule G advantage.
- Players you have not met are gray and nameless ("Unknown 1", "Unknown 2" ...). You meet a player when your fleets or
  colonies share a star with theirs at the end of a turn, when you fight them, or when you sight their ships.
- Once met, you see their real name and color, and you may give them your own private name and color, which nobody
  else ever sees.
"""
from __future__ import annotations

import re

from . import rules
from .state import NEUTRAL, Game, Player

GRAY = "#8a8f99"
HUMAN_PALETTE = ["#e8b4a0", "#b48cff", "#4dd0e1", "#ffd54f", "#ff7ab6", "#5c8dff", "#9ccc65", "#ffffff", "#26a69a",
                 "#ab47bc", "#ef6c00", "#1e88e5", "#c0ca33"]      # all clearly apart from each other and the races
MIN_COLOR_DISTANCE = 60          # RGB distance: colors closer than this are too alike
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_NAME = 24


def races() -> dict[str, dict]:
    return {sd["id"]: sd for sd in rules.sides()}


def _rgb(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def color_distance(a: str, b: str) -> float:
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5


def check_name(name: str) -> str | None:
    n = (name or "").strip()
    if not 1 <= len(n) <= MAX_NAME:
        return f"name: 1 to {MAX_NAME} characters"
    if not all(ch.isprintable() for ch in n):
        return "name: letters, digits, spaces and punctuation only"
    return None


def check_human(name: str, color: str, taken_colors: list[str], taken_names: list[str]) -> str | None:
    """A Human's own name and color (the rules of the 'Humans choose how they appear' decision)."""
    err = check_name(name)
    if err:
        return err
    n = name.strip().lower()
    if n in {r["name"].lower() for r in races().values()} or n in {r["id"] for r in races().values()}:
        return "name: that is a race's name"
    if n.startswith("unknown"):
        return "name: 'Unknown ...' is used for players not met yet"
    if n in {t.lower() for t in taken_names}:
        return "name: another player has it"
    if not HEX_RE.match(color or ""):
        return "color: give it as #rrggbb"
    if any(color_distance(color, r["color"]) < MIN_COLOR_DISTANCE for r in races().values()):
        return "color: too close to a race's color"
    if color_distance(color, GRAY) < MIN_COLOR_DISTANCE:
        return "color: too close to the gray used for players not met yet"
    if any(color_distance(color, c) < MIN_COLOR_DISTANCE for c in taken_colors):
        return "color: too close to another player's color"
    return None


def free_human_color(taken: list[str]) -> str:
    for c in HUMAN_PALETTE:
        if check_human("x", c, taken, []) is None:
            return c
    return HUMAN_PALETTE[0]


def real(p: Player) -> dict:
    """How a player really appears: race name and color (or the player's own, when they share a race), or a Human's
    chosen ones."""
    if p.race:
        r = races()[p.race]
        return {"name": p.title or r["name"], "color": p.color or r["color"], "race": p.race, "human": False}
    return {"name": p.title or "Humans", "color": p.color or HUMAN_PALETTE[0], "race": None, "human": True}


def assign(game: Game, picks: list[dict]) -> None:
    """Give every player a race or a Human identity at the start, following settings.race_choice.
    picks[i] = {"race": side id | "human" | None, "name": ..., "color": ...} for player i (None = no preference).

    With settings.shared_races several players may have the same race: the first keeps the race's name and color,
    the others get their own ("Alp 2" and a free color, unless they chose some). Without it, seats left over when the
    races run out play as Humans."""
    mode = game.settings.race_choice
    share = bool(getattr(game.settings, "shared_races", False))
    all_races = list(races())
    entry_race = {sd["entry"]: sd["id"] for sd in rules.sides()}
    if mode == "by_seat":
        for p in game.players:
            if p.entry in entry_race:
                p.race = entry_race[p.entry]
            else:                                       # entries past the fourth: the races again, or Humans
                p.race = entry_race[(p.entry - 1) % len(entry_race) + 1] if share else None
    elif mode == "random":
        order = game.rng.shuffle(all_races, "shuffle races")
        for i, p in enumerate(game.players):
            if i < len(order):
                p.race = order[i]
            else:
                p.race = game.rng.choice(all_races, f"race seat {i}") if share else None
    else:
        if mode != "pick":
            raise ValueError(f"unknown race choice {mode!r}")
        chosen = [pk.get("race") for pk in picks if pk.get("race") not in (None, "human")]
        if not set(chosen) <= set(all_races):
            raise ValueError("unknown race")
        if len(chosen) != len(set(chosen)) and not share:
            raise ValueError("each race can be taken by one player")
        free = game.rng.shuffle([r for r in all_races if r not in chosen], "shuffle free races")
        for i, (p, pk) in enumerate(zip(game.players, picks)):
            want = pk.get("race")
            if want == "human":
                p.race = None
            elif want:
                p.race = want
            elif free:                                  # no preference (AI seats, players who did not choose)
                p.race = free.pop(0)
            elif share:
                p.race = game.rng.choice(all_races, f"race seat {i}")
            else:
                p.race = None
    _name_players(game, picks if mode == "pick" else [{} for _ in game.players])
    if "G_racial_advantages" in game.settings.optional_rules:
        for p in game.players:
            p.advantage = p.race                       # Humans have no advantage


def _name_players(game: Game, picks: list[dict]) -> None:
    """Humans, and players who share a race with an earlier player, get their own name and color."""
    seen: dict[str, int] = {}
    firsts = []
    for p in game.players:
        if p.race and p.race not in seen:
            seen[p.race] = 0
            firsts.append(p)
    taken_colors = [races()[p.race]["color"] for p in firsts]
    taken_names: list[str] = []
    humans = 0
    for p, pk in zip(game.players, picks):
        if p.race:
            seen[p.race] += 1
            if seen[p.race] == 1:
                continue
            name = (pk.get("name") or "").strip() or f"{races()[p.race]['name']} {seen[p.race]}"
        else:
            humans += 1
            name = (pk.get("name") or "").strip() or f"Humans {humans}"
        color = pk.get("color") or free_human_color(taken_colors)
        err = check_human(name, color, taken_colors, taken_names)
        if err:
            raise ValueError(f"{p.name}: {err}")
        p.title, p.color = name, color.lower()
        taken_colors.append(p.color)
        taken_names.append(name)


# -- contact ---------------------------------------------------------------------------------------------

def _meet(game: Game, a: str, b: str, star: str | None, out: list[dict]) -> None:
    if a == b or NEUTRAL in (a, b):
        return
    pa, pb = game.player(a), game.player(b)
    for x, y in ((pa, pb), (pb, pa)):
        if y.id not in x.met:
            x.met.append(y.id)
            x.met_at[y.id] = {"turn": game.turn, "star": star}
            out.append({"type": "contact", "player": x.id, "other": y.id, "star": star})


def update_contacts(game: Game, events: list[dict]) -> list[dict]:
    """Record who has met whom this turn. Returns one "contact" event per player per new acquaintance."""
    out: list[dict] = []
    present: dict[str, set[str]] = {}
    for f in game.fleets.values():
        if f.at:
            present.setdefault(f.at, set()).add(f.owner)
    for s in game.systems.values():
        for pl in s.planets or []:
            if pl.colony:
                present.setdefault(s.name, set()).add(pl.colony.owner)
                if pl.colony.conqueror:
                    present[s.name].add(pl.colony.conqueror)
    for star, owners in sorted(present.items()):
        o = sorted(owners)
        for i, a in enumerate(o):
            for b in o[i + 1:]:
                _meet(game, a, b, star, out)
    for e in events:
        t = e.get("type")
        if t == "sighting":
            _meet(game, e["player"], e["fleet_owner"], e.get("star"), out)
        elif t in ("battle", "colony_attack", "colony_conquered", "ravaged"):
            ps = sorted(set(e.get("participants") or []))
            for i, a in enumerate(ps):
                for b in ps[i + 1:]:
                    _meet(game, a, b, e.get("star"), out)
    return out


# -- what one player sees ------------------------------------------------------------------------------------

def seen_by(game: Game, viewer: str) -> list[dict]:
    """The player list as `viewer` sees it."""
    me = game.player(viewer)
    out, unknown = [], 0
    for p in game.players:
        base = {"id": p.id, "status": p.status, "entry_known": p.id == viewer}
        if p.id == viewer:
            r = real(p)
            out.append(base | {"side_name": r["name"], "color": r["color"], "race": r["race"], "human": r["human"],
                               "met": True, "me": True, "ai": p.is_ai, "advantage": p.advantage, "real_name": r["name"], "real_color": r["color"]})
        elif p.id in me.met:
            r = real(p)
            lab = me.labels.get(p.id, {})
            out.append(base | {"side_name": lab.get("name") or r["name"], "color": lab.get("color") or r["color"],
                               "race": r["race"], "human": r["human"], "met": True, "me": False, "ai": p.is_ai,
                               "advantage": p.advantage, "met_turn": me.met_at.get(p.id, {}).get("turn"),
                               "met_star": me.met_at.get(p.id, {}).get("star"),
                               "real_name": r["name"], "real_color": r["color"], "labelled": bool(lab)})
        else:
            unknown += 1
            out.append(base | {"side_name": f"Unknown {unknown}", "color": GRAY, "race": None, "human": None,
                               "met": False, "me": False, "ai": None})
    return out


def set_label(game: Game, viewer: str, other: str, name: str | None, color: str | None) -> str | None:
    """Give a met player your own private name and color (None for both: back to their own)."""
    me = game.player(viewer)
    if other == viewer:
        return "that is you"
    if other not in me.met:
        return "you have not met that player yet"
    if not name and not color:
        me.labels.pop(other, None)
        return None
    lab = {}
    if name:
        err = check_name(name)
        if err:
            return err
        lab["name"] = name.strip()
    if color:
        if not HEX_RE.match(color):
            return "color: give it as #rrggbb"
        if color_distance(color, GRAY) < 30:
            return "color: too close to the gray used for players not met yet"
        lab["color"] = color.lower()
    me.labels[other] = lab
    return None

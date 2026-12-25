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

import random
import re

from . import rules
from .settings import Settings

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


def assign(settings: Settings, picks: list[dict], rng: random.Random | None = None) -> list[dict]:
    """A race or a Human identity for every seat at the start, following settings.race_choice.
    picks[i] = {"race": side id | "human" | None, "name": ..., "color": ...} for seat i (None = no preference).
    Gives [{"race": side id or None (Human), "title", "color"}]; title and color are None for a race that appears as itself.

    With settings.shared_races several players may have the same race: the first keeps the race's name and color,
    the others get their own ("Alp 2" and a free color, unless they chose some). Without it, seats left over when the
    races run out play as Humans."""
    rng, mode, share = rng or random.SystemRandom(), settings.race_choice, settings.shared_races
    all_races, n = list(races()), len(picks)
    if mode == "by_seat":
        by_entry = {sd["entry"]: sd["id"] for sd in rules.sides()}
        got = [by_entry.get(e) or (by_entry[(e - 1) % len(by_entry) + 1] if share else None) for e in settings.entries]
    elif mode == "random":
        order = rng.sample(all_races, len(all_races))
        got = [order[i] if i < len(order) else rng.choice(all_races) if share else None for i in range(n)]
    elif mode == "pick":
        chosen = [pk.get("race") for pk in picks if pk.get("race") not in (None, "human")]
        if not set(chosen) <= set(all_races):
            raise ValueError("unknown race")
        if len(chosen) != len(set(chosen)) and not share:
            raise ValueError("each race can be taken by one player")
        free, got = [r for r in all_races if r not in chosen], []
        rng.shuffle(free)
        for pk in picks:
            want = pk.get("race")                       # none: no preference (AI seats, players who did not choose)
            got.append(None if want == "human" else want or (free.pop() if free else rng.choice(all_races) if share else None))
    else:
        raise ValueError(f"unknown race choice {mode!r}")
    return _named(got, picks if mode == "pick" else [{}] * n)


def _named(got: list[str | None], picks: list[dict]) -> list[dict]:
    """Humans, and players who share a race with an earlier player, get their own name and color."""
    out, seen, humans, names = [], {}, 0, []
    colors = [races()[r]["color"] for r in dict.fromkeys(got) if r]
    for i, (race, pk) in enumerate(zip(got, picks)):
        if race:
            seen[race] = seen.get(race, 0) + 1
            if seen[race] == 1:
                out.append({"race": race, "title": None, "color": None})
                continue
            name = (pk.get("name") or "").strip() or f"{races()[race]['name']} {seen[race]}"
        else:
            humans += 1
            name = (pk.get("name") or "").strip() or f"Humans {humans}"
        color = (pk.get("color") or free_human_color(colors)).lower()
        if err := check_human(name, color, colors, names):
            raise ValueError(f"seat {i + 1}: {err}")
        out.append({"race": race, "title": name, "color": color})
        colors.append(color)
        names.append(name)
    return out


def label(name: str | None, color: str | None) -> tuple[str | None, dict | None]:
    """A private name and color for another player: (what is wrong, the label). Neither: back to their own (None)."""
    lab = {}
    if name:
        if err := check_name(name):
            return err, None
        lab["name"] = name.strip()
    if color:
        if not HEX_RE.match(color):
            return "color: give it as #rrggbb", None
        if color_distance(color, GRAY) < 30:
            return "color: too close to the gray used for players not met yet", None
        lab["color"] = color.lower()
    return None, lab or None

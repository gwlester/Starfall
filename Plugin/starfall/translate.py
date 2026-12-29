"""Starfall's state, orders and events in the shapes of the first engine, and back. Used to compare the two engines, and
later to keep the present client working (docs/server/design.md). No rules here."""
from __future__ import annotations

import copy
import re

from gamekit.geometry import GameRng
from gamekit.state import Game, Group, Seat, Site

STANDING = {"targeting": "targeting", "offense": "offense", "defense": "defense", "withdraw": "withdraw", "colony_attack": "siege", "destroy_factories": "scorch", "visitors": "visitors", "quarantine": "quarantine", "prizes": "prizes", "flee": "flee", "cloak": "cloak", "signals": "signals", "course": "course", "origin": "origin"}
OLD_STANDING = {v: k for k, v in STANDING.items()}
STATUS = {"eliminated": "out", "kicked": "frozen"}
COLORS = {"B": "blue", "F": "green", "G": "yellow", "K": "orange", "M": "red"}
OLD_STATUS = {v: k for k, v in STATUS.items()}
CARRIED = ("seat", "user_id", "rejoins_used", "last_research", "advantage", "race", "title", "color", "left", "left_turn", "labels", "target")
STORES = ("population", "factories", "missile_bases", "adv_missile_bases", "mega_missile_bases")


RULES = {"A_simple_growth": "simple_growth", "A_groups_of_5": "groups_of_5", "B_stronger_class2": "stronger_class_2", "C_robotic_cap": "robotic_cap",
         "D_weaker_shields": "weaker_shields", "E_range_12": "range_12", "F_research_cap": "research_cap", "H2_draconis_guards": "guards", "I_life_support": "life_support",
         "J_agriculture": "agriculture", "K_terraforming": "terraforming", "L_trade": "trade", "M_overcrowding": "overcrowding", "N_ship_speeds": "ship_speeds",
         "O_wormholes": "wormholes", "P_jump_gates": "gates", "Q_interdiction": "interdiction", "R_cloaking": "cloaking", "S_harvesting": "harvesting", "T_foresight": "foresight", "U_carriers": "carriers", "V_sensor_buoys": "buoys", "W_resistance": "resistance"}   # (G, the race advantages, is a trait of each seat)
WINS = {"last_human": "last_person", "terran10": "ten_terran", "pop500": "people_500", "guarded_system": "guarded_star", "secret_target": "secret_target"}
OLD_WINS = {v: k for k, v in WINS.items()}
DISASTERS = {"rare": "disasters_rare", "normal": "disasters", "often": "disasters_often"}


def _ren(d: dict, names: dict) -> dict:
    return {names[k]: copy.deepcopy(v) for k, v in d.items()}


# -- state --------------------------------------------------------------------------------------------------

def map_from_old(d: dict) -> dict:
    """A map file of the first engine (format 2) as a map of a pack."""
    return {"id": d["id"], "name": d["name"], "author": d.get("author") or "", "description": d.get("description") or "", "max_seats": int(d.get("max_players") or len(d["entries"])),
            "sites": [{"id": s["name"], "kind": "star", "x": s["x"], "y": s["y"], "attrs": {"color": COLORS[s["type"]]}} for s in d["stars"]],
            "slow_areas": [{k: c[k] for k in ("x", "y", "r", "sides") if c.get(k)} | {"x": c["x"], "y": c["y"]} for c in d.get("clouds") or []],
            "entries": {str(i + 1): [e["x"], e["y"]] for i, e in enumerate(d["entries"])},
            "homes": {str(i + 1): h for i, h in enumerate(d.get("home_stars") or []) if h}} | ({"guarded": d["guarded"]} if d.get("guarded") else {})


def options_from_old(settings: dict, own: dict | None = None) -> dict:
    """The options of a game. `own`: the game's own map, when it is not one of the pack's."""
    return {"map": own["id"] if own else settings["map_id"], "rounds": settings["turns"], "settings": settings, "rules": rules_from_old(settings)} | ({"own_map": own} if own else {}) \
        | ({"goals": {WINS["terran10"]: {"terran": settings["terran_goal"]}}} if settings.get("terran_goal") else {})


def rules_from_old(s: dict) -> list[str]:
    return [RULES[r] for r in s["optional_rules"] if r in RULES] + [WINS[w] for w in s["win_conditions"] if w in WINS] \
        + [DISASTERS[d] for d in [s.get("disasters", "off")] if d in DISASTERS] + ["bioweapons"] * bool(s.get("bioweapons")) + ["expanded_technology"] * bool(s["expanded_tech"]) + ["capitals"] * bool(s.get("capture_the_flag")) \
        + ["shared_research"] * bool(s.get("shared_research"))


def _marks_from_old(o: dict, raw: dict) -> dict:
    """The small state of guards, plague and capitals ("extras")."""
    x, out = o.get("extras") or {}, {}
    if x.get("guards"):
        out["guards"] = {"state": x["guards"], "site": x["guard_star"]} | ({"by": list(x["guards_defeated_by"]), "round": x["guards_defeated_turn"]} if x["guards"] == "defeated" else {})
    if "at_plague" in x:
        out["exposed"] = copy.deepcopy(x["at_plague"])
    if "plague_sites" in x:
        out["emptied"] = {k: _ren(v, {"owner": "owner", "turn": "round", "level": "level"}) for k, v in x["plague_sites"].items()}
    if x.get("capitals"):
        home = [s["name"] for s in x.get("extra_stars") or []] or [raw["homes"][str(p["entry"])] for p in o["players"]]
        out["capitals"] = {p["id"]: _ren(x["capitals"][p["id"]], CAPITAL) | {"home": h} for p, h in zip(o["players"], home)}
    return out


CAPITAL = {"star": "site", "planet": "part", "carrier": "carrier", "from": "from", "fallen": "fallen", "home": "home"}
OLD_CAPITAL = {v: k for k, v in CAPITAL.items()}
EXTRAS = ("guards", "guard_star", "guards_defeated_by", "guards_defeated_turn", "at_plague", "plague_sites", "capitals")


def capital_to_old(c: dict | None) -> dict | None:
    return c and _ren(c, OLD_CAPITAL)


def _extras(g: Game) -> dict:
    m, out = g.marks, {}
    if "guards" in m:
        out |= {"guards": m["guards"]["state"], "guard_star": m["guards"]["site"]}
        if "by" in m["guards"]:
            out |= {"guards_defeated_by": m["guards"]["by"], "guards_defeated_turn": m["guards"]["round"]}
    if "exposed" in m:
        out |= {"at_plague": m["exposed"], "plague_sites": {k: _ren(v, {"owner": "owner", "round": "turn", "level": "level"}) for k, v in m.get("emptied", {}).items()}}
    if "capitals" in m:
        out["capitals"] = {s: capital_to_old(c) for s, c in m["capitals"].items()}
    return out


def from_old(o: dict, pack, own: dict | None = None) -> Game:
    """A running game of the first engine (its to_dict) as a gamekit game."""
    seats = [Seat(p["id"], p["id"], p["name"], p["entry"], STATUS.get(p["status"], p["status"]), p["ai_level"], list(p["techs"]) + ([p["advantage"]] if p["advantage"] else []), dict(p["research_paid"]),
                  {"bonus": p["opening_ip"]}, _ren(p["standing"], STANDING), list(p["met"]),
                  {k: {"turn": v["turn"], "site": v["star"]} for k, v in p["met_at"].items()}, info_from_old(p, pack))
             for p in o["players"]]
    more = (o.get("extras") or {}).get("extra_stars") or []
    raw = own or pack.maps[o["settings"]["map_id"]].raw
    if more and more[0]["name"] not in [s["id"] for s in raw["sites"]]:                                     # the capitals' stars
        own = raw = {**raw, "sites": raw["sites"] + [{"id": s["name"], "kind": "star", "x": s["pos"][0], "y": s["pos"][1], "attrs": {"color": s["color"]}} for s in more]}
    g = Game(o["id"], pack.tag(), options_from_old(o["settings"], own) | {"nobody": pack.game["nobody"]}, seats, GameRng.from_dict(o["rng"]),
             round=o["turn"], stage="before" if o["phase"] == "opening" else "round", next_group=o["next_fleet_no"], marks=_marks_from_old(o, raw))
    m = pack.map_of(g.options)
    for name, s in o["systems"].items():
        g.sites[name] = Site(name, "star", m.pos[name], attrs={"color": s["color"]}, opened=s["planets"] is not None, known_by=list(s["explored_by"]))
        for i, pl in enumerate(s["planets"] or []):
            p = g.sites[f"{name}/{i}"] = Site(f"{name}/{i}", "planet", parent=name, index=i,
                                              attrs={"type": pl["type"], "capacity": pl["capacity"], "rich": pl["mineral_rich"]})
            c = pl["colony"]
            if c:
                p.owner, p.holder, p.held_since, p.since = c["owner"], c["conqueror"], c["conquered_turn"], c["founded_turn"]
                p.stores = {k: c[k] for k in STORES if c[k]} | ({"shield": 1} if c["shield"] else {})
                p.paid, p.last_paid = copy.deepcopy(c["research_paid"]), dict(c["last_research"])
                p.flags = ({"sick": dict(c["plague"])} if c.get("plague") else {}) | ({"due": {"level": c["plague_due"]["level"], "round": c["plague_due"]["turn"]}} if c.get("plague_due") else {})
    entry = {s.id: str(s.entry) for s in seats} | {"neutral": None}
    for f in o["fleets"].values():
        g.groups[f["id"]] = Group(f["id"], f["owner"], dict(f["ships"]), f["pos"], f["at"], None if f["pos"] else entry[f["owner"]], f["destination"],
                                  f["route"], f["last_star"], f["is_task_force"], f["arrived_turn"], f["name"], _ren(f["standing"], STANDING), {"carries": f["plague"]} if f.get("plague") else {})
    return g


def info_from_old(p: dict, pack) -> dict:
    """What a seat carries, with the player's name and color as others see them: their own, or else their race's."""
    race = pack.game["races"].get(p["race"]) or {"name": "Humans", "color": "#e8b4a0"}
    return {k: p[k] for k in CARRIED} | {"title": p["title"] or race["name"], "color": p["color"] or race["color"]}


def to_old(g: Game) -> dict:
    """The parts of the first engine's to_dict that the rules can change, for comparing."""
    return {
        "turn": g.round, "rolls": g.rng.counter, "next_fleet_no": g.next_group,
        "players": {s.id: {"techs": _techs(s.mods, s.info), "research_paid": s.banked, "opening_ip": s.points.get("bonus", 0), "status": OLD_STATUS.get(s.status, s.status),
                           "standing": _ren(s.standing, OLD_STANDING), "met": s.met,
                           "met_at": {k: {"turn": v["turn"], "star": v["site"]} for k, v in s.met_at.items()}} for s in g.seats},
        "systems": {s.id: {"explored_by": s.known_by, "planets": [_planet(p) for p in g.parts(s)] if s.opened else None} for s in g.top_sites()},
        "fleets": {x.id: {"owner": x.owner, "ships": x.units, "pos": x.pos, "at": x.site, "destination": x.goal, "route": x.route, "last_star": x.left,
                          "is_task_force": x.merged, "arrived_turn": x.arrived, "name": x.name, "standing": _ren(x.standing, OLD_STANDING), "plague": x.flags.get("carries", 0)}
                   for x in g.groups.values()},
        "extras": _extras(g),
    }


def _techs(mods: list, info: dict) -> list:
    return [m for m in mods if m != info.get("advantage")]


def _planet(p: Site) -> dict:
    c = None
    if p.owner:
        c = {"owner": p.owner, "conqueror": p.holder, "conquered_turn": p.held_since, "founded_turn": p.since, "shield": bool(p.store("shield")),
             **{k: p.store(k) for k in STORES}, "research_paid": {k: v for k, v in p.paid.items() if v}, "last_research": p.last_paid, "plague": p.flags.get("sick"),
             "plague_due": {"level": p.flags["due"]["level"], "turn": p.flags["due"]["round"]} if "due" in p.flags else None}
    return {"type": p.attrs["type"], "capacity": p.attrs["capacity"], "mineral_rich": p.attrs["rich"], "colony": c}


def pick_old(o: dict) -> dict:
    """The same parts, taken from the first engine's own to_dict."""
    def planet(pl):
        c = pl["colony"]
        keep = ("owner", "conqueror", "conquered_turn", "founded_turn", "shield", *STORES, "last_research", "plague", "plague_due")
        return {"type": pl["type"], "capacity": pl["capacity"], "mineral_rich": pl["mineral_rich"],
                "colony": c and {k: c[k] for k in keep} | {"research_paid": {k: v for k, v in c["research_paid"].items() if v}}}
    fleet = ("owner", "ships", "pos", "at", "destination", "route", "last_star", "is_task_force", "arrived_turn", "name", "standing", "plague")
    return {
        "turn": o["turn"], "rolls": o["rng"]["counter"], "next_fleet_no": o["next_fleet_no"],
        "players": {p["id"]: {k: p[k] for k in ("techs", "research_paid", "opening_ip", "status", "standing", "met", "met_at")} for p in o["players"]},
        "systems": {n: {"explored_by": s["explored_by"], "planets": None if s["planets"] is None else [planet(p) for p in s["planets"]]}
                    for n, s in o["systems"].items()},
        "fleets": {f["id"]: {k: f[k] for k in fleet} for f in o["fleets"].values()},
        "extras": {k: v for k, v in o["extras"].items() if k in EXTRAS and (v or k != "capitals")},
    }


# -- orders ---------------------------------------------------------------------------------------------------

ORDER = {   # the first engine's order type -> (action, {old field: new field})
    "split": ("split", {"fleet_id": "group", "ships": "units", "new_id": "new_id", "name": "name"}),
    "merge": ("merge", {"fleet_ids": "groups", "new_id": "new_id", "name": "name"}),
    "dissolve": ("dissolve", {"fleet_id": "group", "new_ids": "new_ids"}),
    "move": ("move", {"fleet_id": "group", "destination": "to", "route": "route"}),
    "skip_explore": ("skip", {"stars": "sites"}),
    "standing": ("standing", {"fleet_id": "group", **STANDING}),
    "debark": ("land", {"fleet_id": "group", "count": "count", "planet": "part", "want": "want"}),
    "ravage": ("ravage", {"star": "site", "planet": "part", "count": "count"}),
    "destroy_factories": ("destroy_factories", {"star": "site", "planet": "part", "count": "count"}),
    "cut_swarm": ("cut_swarm", {"star": "site", "planet": "part", "count": "count"}),
    "assimilate": ("win_over", {"star": "site", "planet": "part", "stop": "stop"}),
    "unfold": ("unfold", {"fleet_id": "group"}),
    "dispel": ("dispel", {"fleet_id": "group", "star": "site", "planet": "part"}),
    "load_capital": ("load_capital", {"fleet_id": "group"}),
    "land_capital": ("land_capital", {"fleet_id": "group", "planet": "part"}),
    "trade": ("trade", {"fleet_id": "group", "stops": "stops"}),
    "market": ("market", {"player": "seat", "open": "open"}),
    "jump": ("jump", {"fleet_id": "group", "way": "way", "start": "from", "to": "to"}),
    "lay_buoy": ("lay", {"fleet_id": "group", "share": "share", "count": "count", "kind": "kind"}),
    "buoy_line": ("line", {"fleet_id": "group", "start": "from", "to": "to", "every": "every", "kind": "kind"}),
    "load_buoys": ("load", {"fleet_id": "group", "aboard": "aboard", "auto": "auto"}),
    "release": ("release", {"star": "site", "planet": "part", "plague": "plague"}),
}
ENTRY = {"star": "site", "planet": "part", "emigrate": "send", "ships": "units", "installations": "install", "research": "pay", "delays": "delays", "terraform": "terraform", "swarm": "swarm", "mask": "mask", "illusions": "illusions", "buoys": "buoys", "watch": "watch"}
GHOST = {"ship": "unit", "count": "count", "star": "site", "planet": "part", "look": "look"}


def order_from_old(o: dict) -> dict:
    if o["type"] == "production":
        return {"do": "produce", "sites": [_ren(c, ENTRY) | ({"illusions": [_ren(i, GHOST) for i in c["illusions"]]} if c.get("illusions") else {}) for c in o["colonies"]]}
    do, names = ORDER[o["type"]]
    return {"do": do, **{names[k]: copy.deepcopy(v) for k, v in o.items() if k in names}}


def buy_from_old(b: dict) -> dict:
    return {"do": "buy", "units": {"scout": b.get("scouts", 0), "corvette": b.get("corvettes", 0)}, "pay": dict(b.get("research") or {})}


# -- events ----------------------------------------------------------------------------------------------------

EVENT = {   # new type -> (the first engine's type, {new field: old field})
    "move": ("move", {"group": "fleet", "start": "from", "site": "at"}),
    "stopped": ("stopped", {"group": "fleet", "site": "star"}),
    "arrived": ("arrived", {"group": "fleet", "site": "star"}),
    "order_rejected": ("order_rejected", {"seat": "player"}),
    "sighting": ("sighting", {"seat": "player", "site": "star", "by": "fleet_owner", "units": "ships"}),
    "explore_failed": ("exploration_failed", {"seat": "player", "site": "star"}),
    "battle": ("battle", {"site": "star", "seats": "participants"}),
    "siege": ("colony_attack", {"seats": "participants", "site": "star", "part": "planet", "defences": "initial_bases"}),
    "landed": ("debarked", {"seat": "player", "group": "fleet", "site": "star", "part": "planet", "new": "new_colony", "people": "population"}),
    "land_failed": ("debark_failed", {"seat": "player", "group": "fleet"}),
    "captured": ("colony_conquered", {"seats": "participants", "site": "star", "part": "planet"}),
    "hold_lost": ("hold_lost", {"seat": "player", "site": "star", "part": "planet"}),
    "freed": ("colony_reverted", {"seats": "participants", "site": "star", "part": "planet"}),
    "overcrowded": ("overpopulation", {"seats": "participants", "site": "star", "part": "planet"}),
    "abandoned": ("colony_abandoned", {"seats": "participants", "site": "star", "part": "planet"}),
    "upgrade": ("research", {"seat": "player", "site": "star", "part": "planet", "item": "tech"}),
    "production": ("production", {"seat": "player", "site": "star", "part": "planet", "income": "ip", "sent": "emigrated", "people": "population",
                                  "wasted": "lost_ip", "next": "next_production"}),
    "contact": ("contact", {"seat": "player", "site": "star"}),
    "seat_out": ("player_eliminated", {"seat": "player", "seats": "participants", "site": "star"}),
    "guards_back": ("guards_replenished", {"seats": "participants", "site": "star"}),
    "guards_defeated": ("guards_defeated", {"seats": "participants", "site": "star"}),
    "capital_loaded": ("capital_loaded", {"seat": "player", "site": "star", "group": "fleet"}),
    "capital_landed": ("capital_landed", {"seat": "player", "site": "star", "part": "planet"}),
    "capital_failed": ("capital_failed", {"seat": "player"}),
    "toll": ("plague", {"seats": "participants", "site": "star", "part": "planet", "lost": "killed", "people": "population"}),
    "released": ("plague_released", {"seat": "player", "site": "star", "part": "planet"}),
    "not_released": ("plague_kept", {"seat": "player", "site": "star", "part": "planet"}),
    "sent_away": ("scouts_sent_away", {"seats": "participants", "site": "star", "part": "planet"}),
    "people_lost": ("people_lost", {"seat": "player", "site": "star"}),
    "told": ("charts_traded", {"seat": "player", "site": "star", "sites": "stars", "fresh": "news"}),
    "kept_in": ("quarantine", {"seat": "player", "group": "fleet", "site": "star"}),
    "project": ("plague_project", {"seat": "player"}),
    "works_paid": ("terraforming", {"seat": "player", "site": "star", "part": "planet"}),
    "terraformed": ("terraformed", {"seat": "player", "site": "star", "part": "planet"}),
    "swarm_paid": ("swarm", {"seat": "player", "site": "star", "part": "planet"}),
    "swarm_broken": ("swarm_broken", {"seats": "participants", "site": "star", "part": "planet"}),
    "winning": ("assimilation", {"seats": "participants", "site": "star", "part": "planet"}),
    "win_failed": ("assimilation_failed", {"seat": "player", "site": "star", "part": "planet"}),
    "mask_fell": ("mask_fell", {"seat": "player", "site": "star", "part": "planet"}),
    "illusion": ("illusion", {"seat": "player", "site": "star", "part": "planet", "units": "ships"}),
    "dimmed": ("star_dimmed", {"seats": "participants", "site": "star"}),
    "sold": ("trade_sold", {"seat": "player", "group": "fleet", "site": "star", "part": "planet"}),
    "dealt": ("market_visited", {"seat": "player", "site": "star", "part": "planet"}),
    "market_rule": ("market_rule", {"seats": "participants"}),
    "turned_back": ("traders_turned_back", {"seat": "player", "group": "fleet", "site": "star"}),
    "trade_stopped": ("trade_stopped", {"seat": "player", "group": "fleet", "site": "star"}),
    "chased": ("traders_chased", {"seats": "participants", "site": "star"}),
    "prize_home": ("prize_home", {"seat": "player", "site": "star", "units": "ships"}),
    "caught": ("caught_in_well", {"seat": "player", "site": "star", "by": "fleet_owner", "units": "ships"}),
    "passed": ("buoy_report", {"seat": "player", "by": "fleet_owner", "units": "ships", "start": "from"}),
    "buoy_laid": ("buoy_laid", {"seat": "player", "group": "fleet"}),
    "buoy_ended": ("buoy_ended", {"seat": "player"}),
    "buoy_silent": ("buoy_silent", {"seat": "player"}),
    "buoy_shot": ("buoy_shot", {"seat": "player", "group": "fleet"}),
    "overheard": ("overheard", {"seat": "player", "site": "star", "part": "planet", "pay": "research", "built": "ships"}),
    "jumped": ("jumped", {"seat": "player", "group": "fleet", "start": "from", "site": "at"}),
    "jump_waits": ("jump_waits", {"seat": "player", "group": "fleet"}),
    "jump_failed": ("jump_failed", {"seat": "player", "group": "fleet"}),
    "unfolded": ("habitat_unfolded", {"seat": "player", "site": "star", "part": "planet"}),
    "unfold_failed": ("habitat_failed", {"seat": "player", "group": "fleet", "site": "star"}),
    "archive": ("archive_found", {"seat": "player", "site": "star", "item": "tech"}),
    "round_end": ("turn_end", {"round": "turn"}),
}
REASON = {"a group with a prize takes it home first": "an escort takes its captured traders home first",
          "the group is not at a site": "fleet is not at a star", "no suitable place": "no suitable planet",
          "you do not know this site": "planets of this star are not known to you", "no carriers available": "no transports available",
          "you do not hold that site": "you do not hold that colony as conqueror",
          "that group is not carrying your capital": "that fleet is not carrying your capital",
          "the group is not at a site with that part": "the fleet is not at a star with that planet",
          "a capital can land only among your own people": "the capital can land only at a colony of yours",
          "nothing in the group can carry a capital": "the capital needs a transport to travel",
          "your capital is travelling: only the group carrying it can get new orders": "your capital is travelling: only the fleet carrying it can get new orders (Unlimited Ship Communication lifts this)",
          "the group carrying your capital cannot be reorganized": "the fleet carrying your capital cannot be reorganized",
          "the group carrying your capital cannot land people": "the fleet carrying your capital cannot land colonists",
          "carriers move in groups of 5": "transports move in groups of 5",
          "people land in groups of 5 (or all that the group carries)": "colonists land in groups of 5 (or all of the fleet's transports)",
          "some units of this group go only to sites you know": "traders go only to stars you have explored or been told about",
          "some units of this group can never leave their site (split them off first)": "patrol boats, gunboats and monitors cannot leave their star (split them off first)",
          "the carriers have no room for all the boats (split some off first)": "the carriers have no room for all the patrol boats (split some off first)",
          "boats cannot be left behind between the sites": "boats can be left behind only at a star",
          "nothing in the group can unfold": "that fleet has no habitat ship", "armed enemies are there": "enemy warships are there", "there is one already": "that star has a habitat already",
          "it was lost before": "the habitat ship was lost",
          "no armed units left there to do it": "no warships left there to do it"}
SAYS = [(re.compile(a), b) for a, b in (                   # the general engine's words -> the first engine's
    (r"the group is under way and cannot be redirected until it reaches a site", "fleet is in transit and cannot be redirected until it reaches a star"),
    (r"a group must be at a site to receive orders", "fleet must be at a star to receive orders"), (r"the destination must be a site", "destination must be a star"),
    (r"that is off the map", "destination is off the map"), (r"cannot return to the site just left", "cannot return to the star just left"),
    (r"the route must end", "route must end"), (r"the move would end out of supply range", "move would end out of command range"), (r"no site called", "unknown star"),
    (r"split needs positive counts", "split needs positive ship counts"), (r"cannot split off everything", "cannot split off every ship"),
    (r"only a merged group can be dissolved", "only a task force can be dissolved"), (r"at most (\d+) merged groups", r"at most \1 task forces"),
    (r"give either a part or a want", "give either a planet or a want"), (r"you know nothing of (.+)", r"you know no planets at \1"), (r"nobody lives there", "there is no colony there"),
    (r"you cannot do that to your own people", "you cannot do that to your own colony"), (r"someone else holds it", "that colony is held by someone else"),
    (r"^(.+) (\d+): ", r"\1 planet \2: "), (r"payments must be whole numbers", "research amounts must be whole numbers"), (r"needs only (\d+) more$", r"needs only \1 more EDP"),
    (r"out of supply range", "out of command range"), (r"send must be", "emigrate must be"), (r"a captured site sends nobody", "a conquered colony cannot send emigrants"), (r"only (\d+) to send", r"only \1 million people to send"),
    (r"a besieged site cannot build units", "a besieged colony cannot build ships"), (r"you cannot build (\w+) yet", r"you do not have the technology for \1"),
    (r"nothing can be installed at a captured site", "a conquered colony cannot build installations"), (r"at most 1 planet_shield", "one planet shield per planet"),
    (r"at most (\d+) factory", r"at most \1 factories"), (r"spends (\d+) but makes only", r"spends \1 EDP but makes only"), (r"does not produce this round", "does not produce this turn"),
    (r"that costs (\d+); you have (\d+)", r"spending \1 EDP, only \2 available"), (r"group", "fleet"), (r"\bsite\b", "star"))]


def words(text) -> str:
    text = REASON.get(str(text), str(text))
    for pattern, new in SAYS:
        text = pattern.sub(new, text)
    return text


def told(text: str | None) -> str | None:
    """What a technology does. Games begun up to 2026-12-29 keep texts that count in hexes: the same as units."""
    return text and re.sub(r"\bhex(es)?\b", lambda m: "units" if m[1] else "unit", text.replace("in any hex", "anywhere"))


OUTCOME = {"unarmed": "no_warships", "unarmed_left": "no_warships_left", "captured": "conquered"}


def event_to_old(e: dict) -> dict:
    kind, e = e["type"], copy.deepcopy(e)
    if kind == "passage_found":
        return {"type": "passage_found", "player": e["seat"], "name": e["name"], "loose": e["loose"], "leads": e["leads"], "ends": [_end(x) for x in e["ends"]], "turn": e["round"]}
    if kind == "raided":
        t, n, left = {"ravage": ("ravaged", "killed", "population"), "destroy_factories": ("factories_destroyed", "destroyed", "factories"), "cut_swarm": ("swarm_cut", "destroyed", "left")}[e.pop("action")]
        return {"type": t, "participants": e["seats"], "by": e["by"], "owner": e["owner"], "star": e["site"], "planet": e["part"], n: e["destroyed"],
                "asked": e["asked"], left: e["left"], "turn": e["round"]}
    if kind == "raid_failed":
        t = {"ravage": "ravage_failed", "destroy_factories": "factories_failed", "cut_swarm": "swarm_cut_failed"}[e["action"]]
        return {"type": t, "player": e["seat"], "star": e["site"], "planet": e["part"], "reason": REASON.get(e["reason"], e["reason"]), "turn": e["round"]}
    if kind == "explored":
        return {"type": "explored", "player": e["seat"], "star": e["site"], "color": e["attrs"]["color"], "first_time": e["first"], "new_system": e["opened"],
                "lost": e["lost"], "planets": [{"type": p["type"], "capacity": p["capacity"], "mineral_rich": p["rich"]} for p in e["parts"]],
                "contacts": {"ships": [{"owner": x["owner"], "ships": x["units"], "task_force": x["merged"]} | ({"dim": x["dim"]} if "dim" in x else {}) for x in e["groups"]],
                             "colonies": [{"owner": x["owner"], "planet": x["part"], "shield": bool(x["stores"].get("shield"))} for x in e["settled"]]},
                "turn": e["round"]}
    if kind == "mishap":
        return _disaster(e)
    t, names = EVENT[kind]
    out = {names.get(k, "turn" if k == "round" else k): v for k, v in e.items()}
    out["type"] = t
    if "reason" in out:
        out["reason"] = words(out["reason"])
    if "outcome" in out:
        out["outcome"] = OUTCOME.get(out["outcome"], out["outcome"])
    if kind == "toll":
        del out["what"]
    if kind == "seat_out" and out.get("why") == "captured":
        out["why"] = "conquered"
    if kind == "battle":
        for w in out["withdrew"]:
            w["player"], w["fleets"] = w.pop("seat"), w.pop("groups")
    if kind == "siege":
        for r in out["rounds"]:
            r["bases_lost"] = r.pop("defences_lost")
    return out


def _disaster(e: dict) -> dict:
    out = {"type": "disaster", "kind": e["what"], "star": e["site"], "participants": e["seats"], "turn": e["round"]}
    if "settled" in e:
        return out | {"colonies": [{"planet": x["part"], "owner": x["owner"], "killed": x["lost"]} for x in e["settled"]], "ships": e["units"]}
    out |= {"planet": e["part"], "owner": e["owner"]} | {k: e[k] for k in ("stopped_by", "how", "level") if k in e}
    if out.get("how") == "units":
        out["how"] = "ships"
    if "rounds" in e:
        out["turns"] = e["rounds"]
    if "weakened" in e:
        out["shield_halved"] = e["weakened"]
    if "lost" in e:
        out |= {"killed": e["lost"]["population"], "factories": e["lost"]["factories"]}
        if e["what"] == "asteroid":
            out["bases"] = sum(n for k, n in e["lost"].items() if k.endswith("missile_bases"))
    return out


# -- what a player sees -------------------------------------------------------------------------------------------

GRAY = "#8a8f99"                                           # the color of players not met yet
TRACKS = ("ship_speed", "warships", "defense", "industry", "shipboard", "life_support")


def _pt(p):
    return [round(p[0], 3), round(p[1], 3)] if p else None


def _end(e: dict | None) -> dict | None:
    return e and {"pos": _pt(e["pos"]), "star": e["site"]}


def _jump(a: dict) -> dict:
    return {"way": a["way"], "start": a.get("from"), "to": a["to"]}


def _passages(p: dict) -> dict:
    """Wormholes, ruins and gates a player knows. `closed`: the turn in which it opens again (0: it is open, or nobody of the player is there to see)."""
    return {"wormholes": [{"id": w["id"], "name": w["name"], "loose": w["loose"], "closed": w["open"], "ends": [_end(e) for e in w["ends"]]} for w in p["ways"]],
            "ruins": p["ruins"], "gates": [{"star": s, "old": kind == "old", "closed": p["shut"].get(s, 0)} for s, kind in sorted(p["gates"].items())]}


DEVICES = ("gate", "gravity_well", "swarm")                         # things some rules let a colony have; only told where it has them


def view_to_old(v: dict) -> dict:
    """A seat's view in the shape of the first engine's player_view. Not in it: the phase, the limits and
    the result."""
    me, info = v["me"], v["me"]["info"]
    sid = me["id"]
    fleets = [{"id": x["id"], "name": x["name"], "owner": sid, "mine": True, "ships": x["units"], "pos": _pt(x["pos"]), "at": x["site"], "destination": x["goal"],
               "route": [_pt(p) for p in x["route"]], "stops": [_pt(p) for p in x["stops"]], "task_force": x["merged"], "last_star": x["left"],
               "standing": _ren(x["standing"], OLD_STANDING)} | {k: x[k] for k in ("loads", "trade", "prize", "cloak", "signals", "phantom", "damage", "buoy_room", "by_hand", "line") if x.get(k)} | {k: x[k] for k in ("course", "origin", "aboard") if k in x}
              | ({"jump": _jump(x["jump"])} if x.get("jump") else {}) for x in v["mine"]]
    fleets += [{"id": None, "owner": x["owner"], "mine": False, "ships": x["units"], "pos": _pt(x["pos"]), "at": x["site"], "task_force": False} | ({k: x[k] for k in ("dim", "told", "unknown") if k in x}) | ({"cargo": x["aboard"]} if "aboard" in x else {}) | ({"bound_for": _pt(x["goal"]) if isinstance(x["goal"], list | tuple) else x["goal"]} if "goal" in x else {}) | ({"came_from": x["origin"]} if "origin" in x else {}) for x in v["others"]]
    systems, colonies = [], []
    for s in v["sites"]:
        planets = []
        for p in s["parts"]:
            a, has = p["attrs"], {k: p["stores"].get(k, 0) for k in STORES} | {"shield": bool(p["stores"].get("shield"))}
            more = {k: p["stores"][k] for k in DEVICES if p["stores"].get(k)}
            c = None
            if p["owner"] == sid:
                c = {"owner": sid, **has, "conquered_by": p["holder"]} | more
            elif p["owner"]:
                c = {"owner": p["owner"], "shield": has["shield"]} | more | ({k: has[k] for k in STORES if k != "mega_missile_bases" or has[k]} if p["stores"].get("population") else {})
            planets.append({"index": p["index"], "type": a["type"], "capacity": a["capacity"], "mineral_rich": a["rich"], "colony": c, "bonus": p["capacity_for_you"] - a["capacity"], "settle_as": p["counts_as"]} | ({"market": p["market"]} if p.get("market") else {}))
            if "holder" in p:
                held = p["holder"] == sid
                colonies.append({"star": s["id"], "planet": p["index"], "type": a["type"], "capacity": p["capacity"], "mineral_rich": a["rich"], "plague": p["sick"], **has,
                                 "founded_turn": p["since"], "due_now": p["due"], "next_production": p["next"], "research": p["paid"],
                                 "status": "held" if held else "conquered" if p["holder"] else "own", "other": p["owner"] if held else p["holder"]} | {k: p[k] for k in ("works", "swarm_put", "mask", "buoys") if p.get(k)} | ({"assimilated_in": p["winning"]} if "winning" in p else {}) | more)
        if s["known"]:
            systems.append({"name": s["id"], "color": s["attrs"]["color"], "planets": planets} | ({"seen": s["seen"]} if "seen" in s else {}))
    return {"game_id": v["id"], "turn": v["round"], "fleets": fleets, "systems": systems, "colonies": colonies,
            "me": {"id": sid, "name": me["name"], "standing": _ren(me["standing"], OLD_STANDING), "techs": _techs(me["mods"], info), "left": info.get("left"),
                   "advantage": info.get("advantage"), "target": info.get("target"), "status": OLD_STATUS.get(me["status"], me["status"]),
                   "speed": me["speed"], "range": me["reach"], "capital": capital_to_old(v.get("capital"))},
            "players": [_player(s, sid, info.get("labels") or {}) for s in v["seats"]], "research": _research(v),
            "score": score_to_old(v["score"]), "guards": {"star": v["guards"]["site"], "state": v["guards"]["state"]} if "guards" in v else None} | ({"plagues": v["plagues"]} if "plagues" in v else {}) | ({"passages": _passages(v["passages"])} if "passages" in v else {}) | ({"markets": v["markets"]} if "markets" in v else {}) | ({"buoys": v["buoys"]} if "buoys" in v else {}) | ({"dim_stars": v["swarms"]} if "swarms" in v else {}) | ({"foresight": _foresight(v["foresight"])} if "foresight" in v else {})


def _foresight(f: dict) -> dict:
    """What a player can work out. `statistics`: of others, from what the player saw last (None: not researched). `oldest`: the turn of the oldest report."""
    return {"level": f["level"], "statistics": f["statistics"] and [_ren(r, {"seat": "player", "points": "points", "parts": "colonies", "sites": "stars", "people": "population", "counted": "counted", "oldest": "oldest"}) for r in f["statistics"]],
            "foretold": {s: {"techs": x["has"], "paying": x["pays"]} for s, x in f["foretold"].items()}} | ({"illusions": {"most": m["most"], "used": m["used"], "colonies": [{"star": x["site"], "planet": x["part"], "look": x["look"]} for x in m["sites"]],
                                                                                                                         "places": [{"star": x["site"], "planet": x["part"]} for x in m["places"]]}} if (m := f.get("illusions")) else {})


def score_to_old(s: dict) -> dict:
    return {"points": s["points"], **s["count"], "population": s["people"], **({"housed": s["housed"]} if "housed" in s else {})}


def production_to_old(v: dict, pack) -> dict:
    """The production screen: the first engine's production.status. `pack`: in the form for the rules of the game."""
    ups, inst = pack.blocks["produce"]["upgrades"], pack.blocks["produce"]["install"]
    ships, techs = pack.blocks["produce"]["units"], sorted(_techs(v["me"]["mods"], v["me"]["info"]))
    rows = []
    for o in v["producing"]:
        a, s = o["attrs"], o["stores"]
        research = [{"id": m, "track": ups[m]["track"], "level": ups[m]["level"], **u, "effect": told(v["upgrades"][m]["text"]), "halved": v["upgrades"][m]["halved"]}
                    for m, u in sorted(o["upgrades"].items(), key=lambda kv: (ups[kv[0]]["track"], ups[kv[0]]["level"], kv[0]))]
        rows.append({"star": o["site"], "planet": o["part"], "type": a["type"], "capacity": o["capacity"], "mineral_rich": a["rich"],
                     "population": s.get("population", 0), "growth": o["growth"], "population_after_growth": o["people"], "factories": s.get("factories", 0),
                     "missile_bases": s.get("missile_bases", 0), "adv_missile_bases": s.get("adv_missile_bases", 0), "shield": bool(s.get("shield")),
                     "conquered": o["held"], "besieged": o["besieged"], "ip": o["income"], "pays_ip": o["pays"], "bonus_limit": o["bonus_limit"], "research_cap": o["pay_cap"],
                     "emigrate_step": o["lots"], "can_emigrate": not o["held"], "ships": o["units"], "installations": o["install"],
                     "ship_options": [] if o["besieged"] else list(ships), "installation_options": [] if o["held"] else list(inst), "techs": o["usable"],
                     "research": research, "factory_limit": o["most"]["factory"], "factory_cost": o["costs"]["factory"]}
                    | {k: o[k] for k in ("food", "traded", "terraform", "crowded", "collapse", "harvest", "back") if o.get(k)} | ({"swarm_offer": o["swarm"]} if o.get("swarm") else {}) | ({"mask_offer": o["mask"]} if o.get("mask") else {}) | ({"illusion_offer": _ren(o["illusions"], {"cost": "cost", "left": "left", "most": "most", "units": "ships", "looks": "looks"})} if o.get("illusions") else {}) | ({"buoy_offer": o["buoys"]} if o.get("buoys") else {}) | ({"watch_offer": o["watch"]} if o.get("watch") else {}) | ({"assimilated_in": o["winning"]} if o.get("winning") else {}) | {k: s[k] for k in DEVICES if s.get(k)})
    costs = {t: x["costs"] for x in v["producing"][:1] for t in ("x",)}.get("x") or {t: it["cost"] for t, it in inst.items()}
    return {"production_turn": v["round"], "colonies": rows, "techs": techs, "shared_research": bool(pack.blocks["produce"].get("pooled")),
            **({"crowding": c["one_in"]} if (c := pack.blocks["produce"].get("crowding")) else {}),
            "costs": {"ships": {t: {"cost": pack.units[t]["cost"], "pair": pack.units[t].get("cost_pair"), "mobile": "immobile" not in pack.units[t]["tags"]} for t in ships}, "installations": costs,
                      "requires": {"ships": {t: pack.units[t].get("requires") for t in ships}, "installations": {t: it.get("requires") for t, it in inst.items()}}}}


def _player(s: dict, sid: str, labels: dict) -> dict:
    out = {"id": s["id"], "status": OLD_STATUS.get(s["status"], s["status"]), "entry_known": s["id"] == sid, "met": s["met"], "me": s["id"] == sid}
    if not s["met"]:
        return out | {"side_name": s["name"], "color": GRAY, "race": None, "human": None, "ai": None}
    look, lab = s["looks"], labels.get(s["id"], {})
    out |= {"side_name": lab.get("name") or s["name"], "color": lab.get("color") or look["color"], "race": look.get("race"), "human": look.get("race") is None,
            "real_name": s["name"], "real_color": look["color"], "ai": s["ai"], "advantage": next(iter(s["traits"]), None)}
    if out["me"]:
        return out
    return out | {"met_turn": s["met_at"]["turn"], "met_star": s["met_at"]["site"], "labelled": bool(lab)}


def _research(v: dict) -> dict:
    ups, order = v["upgrades"], lambda m: (v["upgrades"][m]["track"], v["upgrades"][m]["level"], m)
    avail = [{"id": m, "track": u["track"], "level": u["level"], "cost": u["cost"], "paid": u["paid"], "halved": u["halved"], "effect": told(u["text"])}
             for m in sorted(ups, key=order) if (u := ups[m])["status"] == "open"]
    tracks: dict = {t: [] for t in [*TRACKS, *sorted({u["track"] for u in ups.values()} - set(TRACKS))]}
    for m in sorted(ups, key=lambda m: (ups[m]["level"], m)):
        u = ups[m]
        row = {"id": m, "level": u["level"], "effect": told(u["text"]), "base_cost": u["base_cost"], "cost": u["cost"], "paid": u["paid"], "halved": u["halved"],
               "by_colony": [{"star": x["site"], "planet": x["part"], "paid": x["paid"]} for x in u["sites"]],
               "status": {"open": "in_progress" if u["paid"] else "available"}.get(u["status"], u["status"])}
        if u["status"] == "locked":
            row["needs"] = " and ".join(m.replace("_", " ") for m in u["needs"]) if "needs" in u else "to meet them first" if "against" in u else f"a level {u['level'] - 1} item in {u['track'].replace('_', ' ')}"
        tracks[u["track"]].append(row)
    return {"owned": [{"id": m, "track": ups[m]["track"], "level": ups[m]["level"], "effect": told(ups[m]["text"])} for m in sorted(ups, key=order) if ups[m]["status"] == "owned"],
            "in_progress": [a for a in avail if a["paid"]], "available": avail, "tracks": tracks, "conquered_techs": v["borrowed"]}

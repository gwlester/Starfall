"""Starfall's plugin: a game as the game engine keeps it, in the words and shapes of Starfall's own pages.

The rules are in `pack/` and `blocks/`, and gamekit carries them out. Here is what a turn-based game with people needs around
them: orders that are saved but not final, who has ended their turn, players who leave and come back, and the end of a game for
lack of people. All of it is kept in the saved game, under marks["desk"]:

    pending {seat: orders}, production {seat: colonies}      saved, checked, and changeable until the turn ends
    ready [seats]                                            who has ended the turn
    quiet                                                    a lesson: computer players do nothing
    result                                                   how it ended

A turn ends when every person who can do something has ended it. The computer players decide at that moment, in the same call.

What a player may ask for are the `play_` functions, and what housekeeping may, the `do_` functions (docs/server/protocol.md of
the engine). Housekeeping always gets `sync` back: who is who, whose turn it is, and how it ended.
"""
from __future__ import annotations

import dataclasses

from gamekit.engine import Context, Refused
from gamekit.plugin import Plugin, Problem
from gamekit.state import Group, Site

from . import orders, translate as tr
from .blocks import buoys, ask, explore, fog, passages, produce, tally, travel

TYPES = {"MoveOrder": "move", "DebarkOrder": "debark", "SplitOrder": "split", "MergeOrder": "merge", "DissolveOrder": "dissolve", "StandingOrder": "standing",
         "SkipExploreOrder": "skip_explore", "RavageOrder": "ravage", "ProductionOrder": "production", "DestroyFactoriesOrder": "destroy_factories",
         "LoadCapitalOrder": "load_capital", "LandCapitalOrder": "land_capital", "ReleaseOrder": "release", "TradeOrder": "trade", "MarketOrder": "market", "JumpOrder": "jump", "CutSwarmOrder": "cut_swarm", "AssimilateOrder": "assimilate", "DispelOrder": "dispel", "UnfoldOrder": "unfold", "LayBuoyOrder": "lay_buoy", "BuoyLineOrder": "buoy_line", "LoadBuoysOrder": "load_buoys"}
WIN_NAMES = {"last_human": "Last human standing", "terran10": "Control {} terran planets", "pop500": "500 million of your own people",
             "guarded_system": "Take the map's guarded star (Fomalhaut on The Frontier) from its 5 neutral guards (turns the guards on)",
             "secret_target": "Secret target: win when the player you were given is eliminated (needs rule D)"}
SCENARIOS = {"standard": "standard", "space_gamer_2": "quick"}
SKIPS = 100                                                # turns that may pass in one call because nobody can do anything


def order_dict(o) -> dict:
    return {"type": TYPES[type(o).__name__], **dataclasses.asdict(o)}


def _round(x):
    if isinstance(x, float):
        return round(x, 2)
    if isinstance(x, list | tuple):
        return [_round(y) for y in x]
    return {k: _round(v) for k, v in x.items()} if isinstance(x, dict) else x


def compact(e: dict) -> dict:
    """An event as a player's report keeps it: numbers to 2 decimals, and no top-level field that is None."""
    return {k: _round(v) for k, v in e.items() if v is not None}


def no(*why) -> dict:
    return {"ok": False, "errors": list(why)}


class Table:
    """One game during one call, with what has happened in it."""

    def __init__(self, plugin, g):
        self.p, self.e, self.g = plugin, plugin.engine, g
        self.events: list[dict] = []
        self.reports: dict[str, list[dict]] = {s.id: [] for s in g.seats}

    # -- what is so ------------------------------------------------------------------------------------------------------
    @property
    def desk(self) -> dict:
        return self.g.marks.setdefault("desk", {"pending": {}, "production": {}, "ready": []})

    @property
    def settings(self) -> dict:
        return self.g.options["settings"]

    @property
    def ctx(self):
        return self.p._context(self.g)

    @property
    def phase(self) -> str:
        return "finished" if self.g.stage == "finished" else "opening" if self.g.stage == "before" else "orders"

    def people(self) -> list:
        """People still playing: not left, not out."""
        return [s for s in self.g.seats if s.info.get("human") and not s.info.get("left") and s.status == "active"]

    def waiting(self) -> list[str]:
        """People who can do something and have not ended their turn."""
        if self.phase == "finished":
            return []
        if self.phase == "opening":
            asked = {r.seat for r in self.g.requests}
            return [s.id for s in self.people() if s.id in asked]
        ctx, ready = self.ctx, self.desk["ready"]

        def can(sid):
            return bool(produce.mine(ctx, sid, due=True)) or any(ctx.allowed("orders.anywhere", sid) or x.pos is None or x.site or not x.route for x in self.g.groups_of(sid))
        return [s.id for s in self.people() if s.id not in ready and can(s.id)]

    # -- what happens ----------------------------------------------------------------------------------------------------
    def tell(self, happened: list[dict], turn: int) -> None:
        """Events of the engine: for everybody in Starfall's shape, and for each seat what it may know of them now."""
        if not happened:
            return
        for e in happened:
            e.setdefault("round", turn)
        for s in self.g.seats:
            self._note(s.id, [tr.event_to_old(e) for e in fog.report(self.ctx, s.id, happened)], turn)
        self.events += [tr.event_to_old(e) for e in happened]

    def _note(self, sid: str, events: list[dict], turn: int) -> None:
        mine = [compact(e) for e in events]
        if self.reports[sid] and self.reports[sid][-1]["turn"] == turn:
            self.reports[sid][-1]["events"] += mine
        else:
            self.reports[sid].append({"turn": turn, "events": mine})

    def shout(self, event: dict) -> None:
        """An event that is Starfall's own, for its participants."""
        self.events.append(event)
        for sid in event["participants"]:
            self._note(sid, [event], event["turn"])

    def audience(self, sid: str) -> list[str]:
        return sorted({sid} | {q.id for q in self.g.seats if sid in q.met})

    def run(self) -> None:
        """Go on until somebody is asked something. Purchases before the first turn by computer players are made here (they are not
        told: no turn has been played yet)."""
        while self.g.stage != "finished":
            turn, begun = self.g.round, self.g.stage != "before"
            if not self.g.requests:
                happened = self.e.run(self.g)
                self.tell(happened if begun else [], turn)
                continue
            r = next((r for r in self.g.requests if r.kind == "buy" and self.g.seat(r.seat).ai), None)
            if r is None:
                return
            self.g, _ = self.e.submit(self.g, r.seat, self.computer(r), r.id)

    def computer(self, r) -> list[dict]:
        if self.desk.get("quiet") and r.kind != "buy":
            return []
        return self.p.ai[self.g.seat(r.seat).ai](self.e, r.seat, None)[0](self.g, r)

    def buy(self, sid: str, actions: list[dict]) -> None:
        self.g, _ = self.e.submit(self.g, sid, actions)
        self.run()

    def resolve(self) -> None:
        """The end of the turn, with the orders that have been saved. An order that has become impossible since is left out."""
        turn, desk, given = self.g.round, self.desk, {}
        for r in self.g.requests:
            s = self.g.seat(r.seat)
            given[r.seat] = self.computer(r) if s.ai else self.saved(r.seat)
        desk |= {"pending": {}, "production": {}, "ready": []}
        happened = []
        for r in list(self.g.requests):
            acts = given[r.seat]
            while True:
                try:
                    self.g, new = self.e.submit(self.g, r.seat, acts, r.id)
                    break
                except Refused as e:
                    bad = {p[0] for p in e.problems if isinstance(p, tuple)}
                    self.p.log.info("orders_dropped", game=self.g.id, seat=r.seat, problems=[tr.words(p[1] if isinstance(p, tuple) else p) for p in e.problems][:5])
                    acts = [a for i, a in enumerate(acts) if i not in bad] if bad else []
            happened += new
        if not self.g.requests and self.g.round == turn and self.g.stage != "finished":                              # nobody was asked
            happened += self.e.run(self.g)
        over = next((e for e in happened if e["type"] == "game_over"), None)
        self.tell([e for e in happened if e is not over], turn)
        if over:
            result = {"reason": "turns" if over["reason"] == "rounds" else over["reason"], "winners": over["winners"], "turn": turn}
            if "reached" in over:
                result["reached"] = {p: [tr.OLD_WINS.get(w, w) for w in ws] for p, ws in over["reached"].items()}
            self.finished(result)
        elif not self.no_people():
            self.run()

    def advance(self, force: bool = False) -> int:
        """End turns while everybody has ended theirs, or cannot do anything. Returns how many."""
        n = 0
        self.no_people()
        while self.phase == "orders" and n < SKIPS and (force or not self.waiting()):
            self.resolve()
            n, force = n + 1, False
        return n

    # -- people who leave, and the end --------------------------------------------------------------------------------------------
    def leave(self, sid: str, how: str) -> None:
        """how: "kicked" or "resigned". The game's settings say what becomes of the empire."""
        g, s, policy = self.g, self.g.seat(sid), self.settings["kicked_policy"]
        if s.info.get("left") or not s.info.get("human"):
            return
        s.info |= {"left": how, "left_turn": g.round}
        self.desk["ready"] = [x for x in self.desk["ready"] if x != sid]
        self.desk["pending"].pop(sid, None), self.desk["production"].pop(sid, None)
        if policy == "ai":
            level = self.settings["takeover_level"]
            s.ai = g.rng.choice(sorted(self.p.ai), f"takeover level {sid}") if level == "random" else level if level in self.p.ai else "balanced"
        else:
            s.status = "frozen"
            g.requests = [r for r in g.requests if r.seat != sid]
            if policy == "remove":
                for x in list(g.groups_of(sid)):
                    del g.groups[x.id]
                for p in g.sites.values():
                    if p.owner == sid:
                        p.clear()
                    elif p.holder == sid:
                        p.holder = p.held_since = None
        self.shout({"type": "player_left", "participants": self.audience(sid), "player": sid, "how": how, "policy": policy, "turn": g.round})

    def no_people(self) -> bool:
        """A game of several people ends when one or none is left; one person's game when that person leaves."""
        if self.phase == "finished":
            return True
        began, left = sum(1 for s in self.g.seats if s.info.get("human")), self.people()
        rules = self.g.options.get("rules", [])
        if began >= 2 and len(left) == 1 and ("capitals" not in rules or "last_person" in rules):
            self.finished({"reason": "last_human", "winners": [left[0].id], "turn": self.g.round})
        elif began and not left:
            self.finished({"reason": "humans", "winners": tally.result(self.ctx)["winners"], "turn": self.g.round})
        return self.phase == "finished"

    def finished(self, result: dict) -> None:
        self.g.stage, self.g.requests = "finished", []
        self.desk["result"] = result
        self.g.result = {**result, "standings": self.standings()}
        self.shout({"type": "game_over", **result, "standings": self.standings(), "humans_left": [s.id for s in self.people()], "participants": [s.id for s in self.g.seats]})

    def standings(self) -> list[dict]:
        out, policy = [], {"ai": "AI since", "freeze": "frozen since", "remove": "removed on"}[self.settings["kicked_policy"]]
        for r in tally.standings(self.ctx):
            s = self.g.seat(r["seat"])
            note = "eliminated" if s.status == "out" else f"{policy} turn {s.info['left_turn']}" if s.info.get("left") else None
            out.append({"player": s.id, **tr.score_to_old(r), "note": note, "place": r["place"]})
        return out

    # -- orders that are not final yet ----------------------------------------------------------------------------------------------
    def saved(self, sid: str) -> list[dict]:
        """A seat's orders, for the engine."""
        made = self.desk["production"].get(sid)
        return [tr.order_from_old(o) for o in self.desk["pending"].get(sid, []) + ([{"type": "production", "colonies": made}] if made is not None else [])]

    def wrong(self, sid: str, items: list[dict]) -> list[list]:
        """[[which, why]] for orders that cannot be given now."""
        try:
            self.e.submit(self.g, sid, [tr.order_from_old(o) for o in items])
        except Refused as e:
            return [[p[0], tr.words(p[1])] if isinstance(p, tuple) else [0, tr.words(p)] for p in e.problems]
        return []

    # -- answers ---------------------------------------------------------------------------------------------------------------------
    def out(self) -> dict:
        """The game after this call, for the engine to keep."""
        return {"state": self.g.to_dict(), "events": self.events, "reports": {k: v for k, v in self.reports.items() if v}, "round": self.g.round, "finished": self.phase == "finished",
                "waiting": [{"seat": s, "request": self.g.round, "kind": self.phase} for s in self.waiting()], "result": self.g.result}

    def sync(self) -> dict:
        """For housekeeping: all it has to know of the game. Not for players: it tells what they may not know of each other."""
        seats = {}
        for s in self.g.seats:
            seen = self.p.engine_view(self.g, s.id)
            seats[s.id] = {"status": tr.OLD_STATUS.get(s.status, s.status), "ai": s.ai, "human": bool(s.info.get("human")), "left": s.info.get("left"), "left_turn": s.info.get("left_turn"), "no_way_back": self.p._no_way_back(self, s) if s.info.get("left") else None,
                           "met": list(s.met), "name": s.info["title"], "color": s.info["color"], "seen": [tr._player(x, s.id, s.info.get("labels") or {}) for x in seen["seats"]]}
        return {"turn": self.g.round, "phase": self.phase, "waiting": self.waiting(), "ready": list(self.desk["ready"]), "result": self.desk.get("result"), "seats": seats}


class Starfall(Plugin):
    # -- the calls every plugin has ----------------------------------------------------------------------------------------------------
    def call_new(self, body: dict) -> dict:
        """options: {settings: a game's settings as housekeeping keeps them, map: its own map or None, setup: what a lesson puts on the
        board, quiet: computer players do nothing, turn: begin here}, or {adopt: a saved game of the server before this one}.
        Each seat: {name, entry, ai or None, human, race, title, color}."""
        o = body.get("options") or {}
        try:
            t = self._adopt(body, o["adopt"]) if "adopt" in o else self._new(body, o)
        except Refused as e:
            raise Problem(422, "refused", *[tr.words(p[1] if isinstance(p, tuple) else p) for p in e.problems]) from e
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            raise Problem(400, "bad_call", f"{type(e).__name__}: {e}") from e
        return {**t.out(), "seats": {s.id: s.ai for s in t.g.seats}}

    def _own(self, d: dict | None) -> dict | None:
        """A game's own map, or None when it is one of ours."""
        raw = tr.map_from_old(d) if d else None
        ours = self.engine.pack.maps
        return None if raw is None or raw["id"] in ours and ours[raw["id"]].raw == raw else raw

    def _new(self, body: dict, o: dict) -> Table:
        s = o["settings"]
        races = "G_racial_advantages" in s["optional_rules"]
        seats = [{"name": x["name"], "entry": x["entry"], "ai": x.get("ai"), "trait": x.get("race") if races else None,
                  "info": tr.info_from_old({"seat": i, "user_id": None, "rejoins_used": 0, "last_research": None, "advantage": x.get("race") if races else None, "race": x.get("race"),
                                            "title": x.get("title"), "color": x.get("color"), "left": None, "left_turn": None, "labels": {}, "target": None}, self.engine.pack) | {"human": bool(x.get("human"))}}
                 for i, x in enumerate(body["seats"])]
        t = Table(self, self.engine.new_game(SCENARIOS.get(s["scenario"], s["scenario"]), seats, body.get("seed"), body.get("id"), tr.options_from_old(s, self._own(o.get("map")))))
        t.desk["quiet"] = bool(o.get("quiet"))
        self._set_up(t, o.get("setup") or {})
        t.run()
        if not s.get("opening_purchase", True):
            for r in list(t.g.requests):
                if r.kind == "buy":
                    t.buy(r.seat, [{"do": "buy"}])
        while t.g.round < o.get("turn", 1):                # a lesson that begins later
            t.resolve()
        t.advance()
        return t

    def _set_up(self, t: Table, setup: dict) -> None:
        """A lesson's own pieces: star systems it depends on, and other players' colonies and fleets."""
        g = t.g
        for star, planets in setup.get("systems", {}).items():
            for i, (kind, capacity, rich) in enumerate(planets):
                g.sites[f"{star}/{i}"] = Site(f"{star}/{i}", "planet", parent=star, index=i, attrs={"type": kind, "capacity": capacity, "rich": bool(rich)})
            g.sites[star].opened = True
        for c in setup.get("colonies", []):
            star = g.sites[c["star"]]
            if not star.opened:
                step = next(x for x in self.engine.pack.form(g.options).steps("round", g.sides(), g.options.get("scenario")) if x["block"] == "explore")
                explore.Explore._open(Context(self.engine.pack, g, step), star)
            if c["owner"] not in star.known_by:
                star.known_by.append(c["owner"])
            p = g.sites[f"{c['star']}/{c['planet']}"]
            p.owner, p.since, p.stores = c["owner"], 0, {k: n for k, n in (("population", c["population"]), ("missile_bases", c.get("missile_bases", 0))) if n}
        for f in setup.get("fleets", []):
            gid = g.new_group_id(f["owner"])
            g.groups[gid] = Group(gid, f["owner"], dict(f["ships"]), g.sites[f["at"]].pos, f["at"], name=travel.default_name(t.ctx, f["owner"], f["ships"]))

    def _adopt(self, body: dict, old: dict) -> Table:
        """A running game of the server before this one: {state, pending, prod_pending, history, map}."""
        d = old["state"]
        g = tr.from_old(d, self.engine.pack, self._own(old.get("map")))
        g.id = body.get("id") or g.id
        for s, p in zip(g.seats, d["players"]):
            s.info["human"] = bool(p["user_id"])
            s.info["user_id"] = None
            s.mods = list(dict.fromkeys(s.mods))
        t = Table(self, g)
        t.desk["quiet"] = bool(d["extras"].get("passive_ai"))
        if d["phase"] == "finished":
            g.stage = "finished"
            t.desk["result"] = d["result"]
            g.result = {**d["result"], "standings": t.standings()}
        else:
            self._ask_again(t, {p["id"] for p in d["players"] if p["opening_done"]})
        t.desk["pending"] = {p: list(items) for p, items in (old.get("pending") or {}).items()}
        t.desk["production"] = {p: list(c) for p, c in (old.get("prod_pending") or {}).items()}
        t.desk["ready"] = list(old.get("ready") or [])
        t.reports = {s.id: list((old.get("history") or {}).get(s.id, [])) for s in g.seats}
        return t

    @staticmethod
    def _ask_again(t: Table, bought: set) -> None:
        t.e.run(t.g)
        t.g.requests = [r for r in t.g.requests if not (r.kind == "buy" and r.seat in bought)]
        t.run()

    def call_view(self, body: dict) -> dict:
        t, sid = Table(self, self._load(body)), body.get("seat")
        self._seat(t.g, sid)
        return {"view": self.view(t, sid)}

    def engine_view(self, g, sid: str) -> dict:
        return self._view(g, sid)

    # -- what a player sees ----------------------------------------------------------------------------------------------------------------
    def view(self, t: Table, sid: str) -> dict:
        g, me, s = t.g, t.g.seat(sid), t.settings
        new = self.engine_view(g, sid)
        v, desk = tr.view_to_old(new), t.desk
        v["phase"] = t.phase
        v["limits"] = {"turns": s["turns"], "win_conditions": [{"id": c, "name": WIN_NAMES[c].format(s.get("terran_goal") or 10)} for c in s["win_conditions"] if c in WIN_NAMES]}
        v["me"] |= {"entry": [round(x, 3) for x in self.engine.pack.map_of(g.options).entry(me.entry)], "advantage_text": self.engine.pack.modifiers.get(me.info.get("advantage"), {}).get("text"),
                    "ai_level": me.ai if me.info.get("left") else None}
        v["result"] = {**(desk.get("result") or {}), "table": self._table(t)} if t.phase == "finished" else None
        v["pending"] = desk["pending"].get(sid, [])
        made = desk["production"].get(sid)
        v["production"] = tr.production_to_old(new, t.ctx.pack) | {"submitted": made is not None, "order": made}
        asked = any(r.seat == sid for r in g.requests)
        v["opening"] = {"ip": me.points.get("bonus", 0)} if t.phase == "opening" and asked else None
        v["ready"], v["waiting"] = sid in desk["ready"], t.waiting()
        return v

    def _table(self, t: Table) -> list[dict]:
        won, out = t.desk["result"].get("winners", []), []
        for r in t.standings():
            s = t.g.seat(r["player"])
            out.append(r | {"name": s.info["title"], "color": s.info["color"], "ai_level": s.ai if not s.info.get("human") or s.info.get("left") else None, "winner": s.id in won})
        return out

    # -- what a player may do -----------------------------------------------------------------------------------------------------------------
    def _special(self, kind: str, body, *seat) -> dict:
        """As for every plugin, but with a Table; a player who no longer plays can only look."""
        f = getattr(self, f"{kind}_{body.get('name')}", None)
        if f is None or not isinstance(body.get("args"), dict):
            raise Problem(404, "unknown_call", f"no {kind} {body.get('name')!r}")
        t = Table(self, self._load(body))
        for s in (*seat, *([body["args"]["seat"]] if "seat" in body["args"] else [])):
            self._seat(t.g, s)
        if kind == "do":
            before = {s.id: s.ai for s in t.g.seats}
            answer = f(t, **body["args"])
            out = {"answer": {**(answer if answer is not None else {"ok": True}), "sync": t.sync()}}
            now = {s.id: s.ai for s in t.g.seats}
            return out if f.__name__ in LOOKS else {**out, "changed": t.out(), "seats": {k: v for k, v in now.items() if v != before[k]}}
        me = t.g.seat(seat[0])
        if f.__name__ not in LOOKS and (me.status != "active" or me.ai or me.info.get("left") or t.phase == "finished"):
            return {"answer": no("you are no longer playing in this game")}
        try:
            answer = f(t, seat[0], body["args"])
        except orders.OrderParseError as e:
            return {"answer": no([0, str(e)])}
        return {"answer": answer, **({"changed": t.out()} if f.__name__ not in LOOKS and answer.get("ok") else {})}

    def play_map(self, t: Table, sid: str, a: dict) -> dict:
        m = t.ctx.map
        lo_x, lo_y, hi_x, hi_y = m.bounds
        return {"id": m.raw["id"], "name": m.raw["name"], "bounds": [lo_x, lo_y, hi_x, hi_y], "stars": [{"name": s.id, "pos": tr._pt(s.pos), "color": s.attrs["color"]} for s in sorted(t.g.top_sites(), key=lambda s: s.id)],
                "clouds": [[[*tr._pt(c), round(r, 4), k] for c, r, k in zip(area.centers, area.radii, area.sides)] for area in m.slow], "entries": {k: tr._pt(m.entry(k)) for k in m.entries}}

    def play_route(self, t: Table, sid: str, a: dict) -> dict:
        dest, ctx = str(a.get("to", "")), t.ctx
        if a.get("way"):                                   # through a wormhole or a gate
            gate = a["way"] == "gate"
            bad, route, _ = passages.plan(ctx, sid, {"group": a.get("fleet"), "way": a["way"], "from": a.get("start"), "to": dest if gate else int(dest) if dest in ("0", "1") else None})
            return {"error": tr.words(bad)} if bad else self._route(ctx, t.g.groups[a["fleet"]], route)
        if a.get("start") and buoys.data(ctx):              # a line of buoys
            try:
                a = a | {"every": float(a.get("every") or 0), "count": int(a.get("count") or 0)}
                ends = {k: [float(v) for v in a[k].split(",")] if "," in a[k] else a[k] for k in ("start", "to")}
            except (KeyError, ValueError):
                return {"error": "bad destination"}
            bad, route, goal, line = buoys.plan(ctx, sid, {"group": a.get("fleet"), "from": ends["start"], "to": ends["to"], "every": a["every"]}, a["count"])
            return {"error": tr.words(bad)} if bad else self._route(ctx, t.g.groups[a["fleet"]], route) | {"spots": [tr._pt(p) for p in line["spots"]], "goal": goal}
        if "," in dest:
            try:
                dest = [float(v) for v in dest.split(",")]
            except ValueError:
                return {"error": "bad destination"}
        bad, route, _ = travel.plan(ctx, sid, {"do": "move", "group": a.get("fleet"), "to": dest})
        if bad:
            return {"error": tr.words(bad)}
        return self._route(ctx, t.g.groups[a["fleet"]], route)

    @staticmethod
    def _route(ctx, x, route: list) -> dict:
        start, stops = travel.start_of(ctx, x), travel.stops(ctx, x, route)
        pts = [start] + [p for p in route if p != start]
        return {"route": [tr._pt(p) for p in route], "stops": [tr._pt(p) for p in stops], "length": round(sum(travel.dist(p, q) for p, q in zip(pts, pts[1:])), 2), "turns": len(stops)}

    def play_orders(self, t: Table, sid: str, a: dict) -> dict:
        given = orders.parse(a.get("orders", []))
        if any(isinstance(o, orders.ProductionOrder) for o in given.orders):
            return no([0, "send production with /production"])
        if t.phase != "orders":
            return no([0, "make your opening purchase first"])
        items = [order_dict(o) for o in given.orders]
        if bad := t.wrong(sid, items):
            return no(*bad)
        t.desk["pending"][sid] = items
        return {"ok": True}

    def play_production(self, t: Table, sid: str, a: dict) -> dict:
        if t.phase != "orders" or not produce.mine(t.ctx, sid, due=True):
            return no("none of your colonies produces this turn")
        try:
            given = orders.parse([{"type": "production", "colonies": a.get("colonies", [])}])
        except orders.OrderParseError as e:
            return no(str(e))
        if bad := t.wrong(sid, [order_dict(o) for o in given.orders]):
            return no(*[why for _, why in bad])
        t.desk["production"][sid] = given.orders[0].colonies
        return {"ok": True}

    def play_reorganize(self, t: Table, sid: str, a: dict) -> dict:
        given, errors = [tr.order_from_old(order_dict(o)) for o in orders.parse(a.get("orders", [])).orders], []
        for i, x in enumerate(given):
            bad = travel.regroup(t.ctx, sid, x) if x["do"] in ("split", "merge", "dissolve") else "only split, merge and dissolve orders are allowed here"
            if bad:
                errors.append([i, tr.words(bad)])
        if errors:
            return no(*errors)
        if sid in t.desk["pending"]:
            t.desk["pending"][sid] = [o for o in t.desk["pending"][sid] if o.get("fleet_id") is None or o["fleet_id"] in t.g.groups]
        return {"ok": True}

    def play_rename(self, t: Table, sid: str, a: dict) -> dict:
        x = t.g.groups.get(a.get("fleet_id"))
        if x is None or x.owner != sid:
            return {"ok": False, "error": "no such fleet"}
        try:
            new = travel.clean_name(a.get("name", ""))
        except ValueError as e:
            return {"ok": False, "error": tr.words(e)}
        if new.lower() != x.name.lower() and travel.taken(t.ctx, sid, new):
            return {"ok": False, "error": f"you already have a fleet called '{new}'"}
        x.name = new
        return {"ok": True, "name": new}

    def play_opening(self, t: Table, sid: str, a: dict) -> dict:
        if t.phase != "opening":
            return no("the opening purchase is over")
        if not any(r.seat == sid for r in t.g.requests):
            return no("opening purchase already made")
        try:
            t.buy(sid, [tr.buy_from_old(a.get("buy") or {})])
        except Refused as e:
            return no(*[tr.words(p) for p in e.problems])
        t.advance()
        return {"ok": True}

    def play_end_turn(self, t: Table, sid: str, a: dict) -> dict:
        if t.phase == "opening":
            return no("make your opening purchase first")
        before, ready = t.g.round, t.desk["ready"]
        if sid not in ready:
            ready.append(sid)
        n = t.advance()
        return {"ok": True, "turn": t.g.round, "phase": t.phase, "resolved": n, "auto_skipped": max(0, n - 1), "waiting": t.waiting() if t.g.round == before else []}

    # -- what housekeeping may do -----------------------------------------------------------------------------------------------------------------
    def do_sync(self, t: Table) -> None:
        pass

    def do_end_turn(self, t: Table, seat: str) -> dict:
        """For a lesson, where housekeeping looks first whether the step is done."""
        return self.play_end_turn(t, seat, {})

    def do_look(self, t: Table, seat: str) -> dict:
        """What a lesson checks: the seat's fleets and its saved orders."""
        return {"fleets": [{"id": x.id, "ships": dict(x.units), "at": x.site} for x in t.g.groups_of(seat)], "orders": t.desk["pending"].get(seat, []), "production": t.desk["production"].get(seat)}

    def do_force(self, t: Table) -> None:
        t.advance(force=True)

    def do_leave(self, t: Table, seat: str, how: str) -> None:
        t.leave(seat, how)
        self._go_on(t)

    def do_rejoin(self, t: Table, seat: str) -> dict:
        s = t.g.seat(seat)
        why = self._no_way_back(t, s)
        if why:
            return no(why)
        s.info |= {"left": None, "left_turn": None, "rejoins_used": s.info.get("rejoins_used", 0) + 1}
        s.ai = None
        if s.status == "frozen":
            s.status = "active"
            if t.phase == "orders":
                t.ctx.ask(seat, "orders", default=[], allow=ask.allowed(t.ctx))
        t.shout({"type": "player_back", "participants": t.audience(seat), "player": seat, "turn": t.g.round})
        return {"ok": True}

    @staticmethod
    def _no_way_back(t: Table, s) -> str | None:
        limit = t.settings["rejoin_limit"]
        return ("that player has not left" if not s.info.get("left") else "the empire was removed" if t.settings["kicked_policy"] == "remove"
                else ("no rejoins left" if limit else "this game allows no rejoining") if s.info.get("rejoins_used", 0) >= limit else "the game is over" if t.phase == "finished" else None)

    def do_overdue(self, t: Table, turn: int, phase: str) -> None:
        """The time limit of this turn has passed: whoever could act and did not is out of the game, or skipped, as the settings say. Then the
        turn ends. If the game has gone on since, nothing happens: a late call must not touch the next turn."""
        if (t.g.round, t.phase) != (turn, phase):
            return
        late = t.waiting()
        if t.phase == "opening":
            for sid in late:
                t.buy(sid, [{"do": "buy"}])
        else:
            for sid in late:
                if t.settings["missed_turn"] == "skip":
                    t.desk["pending"].pop(sid, None), t.desk["production"].pop(sid, None)
                    t.shout({"type": "turn_skipped", "participants": t.audience(sid), "player": sid, "turn": t.g.round})
                else:
                    t.leave(sid, "kicked")
            t.advance(force=True)

    def do_finish(self, t: Table, reason: str = "admin") -> None:
        if t.phase != "finished":
            t.finished({"reason": reason, "winners": tally.result(t.ctx)["winners"], "turn": t.g.round})

    def do_label(self, t: Table, seat: str, other: str, label: dict | None) -> dict:
        """The seat's private name and color for a player it has met; housekeeping has checked them."""
        s = t.g.seat(seat)
        if other not in s.met:
            return no("that is you" if other == seat else "you have not met that player yet")
        labels = s.info.setdefault("labels", {})
        labels.pop(other, None)
        if label:
            labels[other] = label
        return {"ok": True}

    def _go_on(self, t: Table) -> None:
        if t.phase == "opening" and not t.no_people():
            for r in list(t.g.requests):                   # whoever left does not buy
                s = t.g.seat(r.seat)
                if s.info.get("left"):
                    t.buy(r.seat, [{"do": "buy"}])
        t.advance()


LOOKS = {"play_map", "play_route", "do_sync", "do_look"}


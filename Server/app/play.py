"""One running game: the engine state plus the orders waiting for the end of the turn and each player's history.

`GameRun` turns into a plain dict (`to_body`) for storage and back (`from_body`). Its methods take a player id and
return (status, json) like an HTTP handler, so the local server and the Lambda handlers can share them.
"""
from __future__ import annotations

import dataclasses

from engine import ai, fleets, movement, orders, production, seats, setup, space, turn, view
from engine import gamemap
from engine.gamemap import GameMap
from engine.state import Game

TYPE_NAMES = {"MoveOrder": "move", "DebarkOrder": "debark", "SplitOrder": "split", "MergeOrder": "merge",
              "DissolveOrder": "dissolve", "StandingOrder": "standing", "SkipExploreOrder": "skip_explore",
              "RavageOrder": "ravage", "ProductionOrder": "production",
              "DestroyFactoriesOrder": "destroy_factories", "LoadCapitalOrder": "load_capital",
              "LandCapitalOrder": "land_capital"}


def order_to_dict(o) -> dict:
    return {"type": TYPE_NAMES[type(o).__name__], **dataclasses.asdict(o)}



def _round(x):
    if isinstance(x, float):
        return round(x, 2)
    if isinstance(x, list):
        return [_round(y) for y in x]
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return x


def compact(e: dict) -> dict:
    """A report event as kept in the history (ToDo 1): numbers to 2 decimals (positions are shown to 1), and no
    top-level field that is None. Nested None values stay: some mean something (a planet you cannot settle)."""
    return {k: _round(v) for k, v in e.items() if v is not None}

class GameRun:
    def __init__(self, game: Game, gmap: GameMap, pending=None, prod_pending=None, history=None, log=None,
                 map_dict: dict | None = None, theme: dict | None = None):
        self.game, self.gmap = game, gamemap.for_game(game, gmap)     # plus any stars this game added (capitals)
        self.map_dict = map_dict                    # the game's own copy of its map (R42-7); None: a built-in map
        self.theme = theme                          # the game's own copy of a creator's theme (item 11); None: built-in
        self.pending: dict[str, orders.OrderSet] = pending or {}
        self.prod_pending: dict[str, orders.ProductionOrder] = prod_pending or {}
        self.history: dict[str, list[dict]] = history or {}
        self.log = log or (lambda *a, **k: None)
        self.new_events: list[dict] = []           # recorded since the last save (the service posts them to chat)

    # -- storage --------------------------------------------------------------------------------------
    def to_body(self) -> dict:
        return {"state": self.game.to_dict(),
                "pending": {p: [order_to_dict(o) for o in s.orders] for p, s in self.pending.items()},
                "prod_pending": {p: o.colonies for p, o in self.prod_pending.items()},
                "history": self.history} | ({"map": self.map_dict} if self.map_dict else {}) | ({"theme": self.theme} if self.theme else {})

    @classmethod
    def from_body(cls, body: dict, gmap: GameMap, log=None) -> "GameRun":
        return cls(Game.from_dict(body["state"]), gmap,
                   {p: orders.parse(items) for p, items in body.get("pending", {}).items()},
                   {p: orders.ProductionOrder(list(c)) for p, c in body.get("prod_pending", {}).items()},
                   body.get("history", {}), log, body.get("map"), body.get("theme"))

    # -- opening purchase -------------------------------------------------------------------------------
    def finish_opening_if_done(self) -> None:
        if self.game.phase == "opening" and all(p.opening_done for p in self.game.players):
            self.game.phase = "orders"
            fleets.ensure_names(self.game)

    def opening(self, pid, buy):
        if self.game.phase != "opening":
            return 200, {"ok": False, "errors": ["the opening purchase is over"]}
        try:
            setup.apply_opening_purchase(self.game, pid, buy or {})
        except (setup.SetupError, ValueError, TypeError) as e:
            return 200, {"ok": False, "errors": [str(e)]}
        self.finish_opening_if_done()
        return 200, {"ok": True}

    def opening_defaults(self, pids=None) -> None:
        """Make the opening purchase for AI seats, and (empty) for any listed human who has not made it."""
        for p in self.game.players:
            if not p.opening_done and (p.is_ai or (pids is not None and p.id in pids)):
                setup.apply_opening_purchase(self.game, p.id, ai.opening_purchase(self.game, p.id) if p.is_ai else {})
        self.finish_opening_if_done()

    # -- what a player sees -------------------------------------------------------------------------------
    def get_view(self, pid):
        v = view.player_view(self.game, self.gmap, pid)
        v["pending"] = [order_to_dict(o) for o in self.pending.get(pid, orders.OrderSet()).orders]
        v["production"] = production.status(self.game, self.gmap, pid)
        v["production"]["submitted"] = pid in self.prod_pending
        v["production"]["order"] = self.prod_pending[pid].colonies if pid in self.prod_pending else None
        me = self.game.player(pid)
        v["opening"] = None if me.opening_done else {"ip": me.opening_ip}
        return 200, v

    def get_static_map(self):
        return 200, view.static_map(self.gmap)

    def get_report(self, pid):
        return 200, {"turns": list(reversed(self.history.get(pid, [])))}

    def route_preview(self, pid, fleet_id, dest):
        if "," in dest:
            try:
                dest = [float(v) for v in dest.split(",")]
            except ValueError:
                return 200, {"error": "bad destination"}
        order = orders.MoveOrder(fleet_id, dest, None)
        err, route, _star = movement._plan_move(self.game, self.gmap, pid, order)
        if err:
            return 200, {"error": err}
        f = self.game.fleets[fleet_id]
        start = movement.start_of(self.game, self.gmap, f)
        stops = movement.turn_stops(self.game, self.gmap, f, route)
        pts = [start] + [p for p in route if p != start]
        return 200, {"route": [view._pt(p) for p in route], "stops": [view._pt(p) for p in stops],
                     "length": round(space.path_length(pts), 2), "turns": len(stops)}

    # -- orders -----------------------------------------------------------------------------------------
    def post_orders(self, pid, items):
        try:
            os_ = orders.parse(items)
        except orders.OrderParseError as e:
            return 400, {"errors": [[0, str(e)]]}
        if any(isinstance(o, orders.ProductionOrder) for o in os_.orders):
            return 400, {"errors": [[0, "send production with /production"]]}
        errors = turn.validate_orders(self.game, self.gmap, pid, os_)
        if errors:
            self.log("orders_rejected", "warning", user=pid, errors=errors, orders=items,
                     fleets=sorted(f.id for f in self.game.fleets_of(pid)))
            return 200, {"ok": False, "errors": errors}
        self.pending[pid] = os_
        self.log("orders_accepted", user=pid, count=len(os_.orders))
        return 200, {"ok": True}

    def post_production(self, pid, items):
        if not production.colony_rows(self.game, pid, due_only=True):
            return 200, {"ok": False, "errors": ["none of your colonies produces this turn"]}
        try:
            os_ = orders.parse([{"type": "production", "colonies": items}])
        except orders.OrderParseError as e:
            return 400, {"ok": False, "errors": [str(e)]}
        errors = production.validate(self.game, self.gmap, pid, os_.orders[0])
        if errors:
            self.log("production_rejected", "warning", user=pid, errors=errors, order=items)
            return 200, {"ok": False, "errors": errors}
        self.prod_pending[pid] = os_.orders[0]
        self.log("production_accepted", user=pid, colonies=len(items))
        return 200, {"ok": True}

    def reorganize(self, pid, items):
        if self.game.phase not in ("orders", "opening"):
            return 200, {"ok": False, "errors": [[0, "fleets can be reorganized only while orders are being given"]]}
        try:
            os_ = orders.parse(items)
        except orders.OrderParseError as e:
            return 400, {"errors": [[0, str(e)]]}
        errors = fleets.reorganize_now(self.game, pid, os_)
        self.log("reorganized", user=pid, ok=not errors, errors=errors, orders=items)
        if not errors and pid in self.pending:
            mine = set(self.game.fleets)
            self.pending[pid].orders = [o for o in self.pending[pid].orders
                                        if getattr(o, "fleet_id", None) is None or o.fleet_id in mine]
        return 200, ({"ok": False, "errors": errors} if errors else {"ok": True})

    def rename(self, pid, fleet_id, name):
        try:
            return 200, {"ok": True, "name": fleets.rename_fleet(self.game, pid, fleet_id, name)}
        except ValueError as e:
            return 200, {"ok": False, "error": str(e)}

    # -- resolution -------------------------------------------------------------------------------------
    def _record(self, events, turn_no):
        self.new_events += events
        for p in self.game.players:
            mine = [compact(e) for e in view.report_for(events, p.id)]
            hist = self.history.setdefault(p.id, [])
            if hist and hist[-1]["turn"] == turn_no:
                hist[-1]["events"] += mine
            else:
                hist.append({"turn": turn_no, "events": mine})

    def resolve_one(self) -> list[dict]:
        """Resolve the current turn with the orders given (AI seats decide now)."""
        for q, po in self.prod_pending.items():
            self.pending.setdefault(q, orders.OrderSet()).orders.append(po)
        self.prod_pending = {}
        turn_no = self.game.turn
        ai.fill_orders(self.game, self.gmap, self.pending)
        events = turn.resolve_turn(self.game, self.gmap, self.pending)
        self.pending = {}
        self._record(events, turn_no)
        self.log("turn_resolved", game=self.game.id, turn=turn_no)
        return events

    def humans(self) -> list:
        return seats.humans(self.game)

    def waiting_for(self, ready: set[str]) -> list[str]:
        """Human players who could still act and have not ended their turn."""
        return [p.id for p in self.humans() if p.id not in ready and turn.can_act(self.game, self.gmap, p.id)]

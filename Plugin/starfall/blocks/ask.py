"""Steps in which players give orders: everyone's orders for the round, and purchases before the first one."""
from __future__ import annotations

from gamekit.state import NOBODY, Group
from gamekit.blocks import Block, register
from . import cloak, foresight, illusions


def allowed(ctx) -> list[str] | None:
    """The orders there are in this game."""
    from . import buoys, habitat, harvest, passages, plagues, trade
    allow = ctx.step.get("allow")
    return [*allow, *["release"] * bool(plagues.data(ctx)), *["trade", "market"] * bool(trade.data(ctx)), *["jump"] * bool(passages.data(ctx)), *["cut_swarm"] * bool(harvest.data(ctx)), *["unfold"] * bool(habitat.data(ctx)), *["win_over"] * bool(foresight.data(ctx)), *["dispel"] * bool(illusions.data(ctx)), *["lay", "line", "load"] * bool(buoys.data(ctx))] if allow else allow


@register("ask")
class Ask(Block):
    """Every acting seat gives its orders for the round; later steps carry them out."""

    def run(self, ctx) -> bool:
        if not ctx.game.work.get("asked"):
            ctx.game.work["asked"] = True
            for s in ctx.acting():
                ctx.ask(s.id, "orders", default=[], allow=allowed(ctx))
        return not ctx.game.requests

    def answer(self, ctx, req, actions) -> bool:
        from gamekit.engine import Context, Refused
        from . import buoys, capital, habitat, plagues, produce, sites, trade, travel
        allow = allowed(ctx)
        errors = [(i, f"unknown order {a.get('do')!r}") for i, a in enumerate(actions) if allow and a.get("do") not in allow]
        if not errors:
            from .fog import known_game
            # (where a seat sees only what was, a refusal must not tell what is: the order is looked at as the seat sees things, and may fail later)
            trial = Context(ctx.pack, known_game(ctx, req.seat) if foresight.data(ctx) else ctx.game.copy())
            errors = capital.load(trial, req.seat, actions) + travel.apply_orders(trial, req.seat, actions)
            errors += buoys.check_orders(trial, req.seat, actions) + plagues.check_orders(trial, req.seat, actions) + trade.check_orders(trial, req.seat, actions)
            errors += habitat.check_orders(trial, req.seat, actions) + foresight.check_orders(trial, req.seat, actions) + illusions.check_orders(trial, req.seat, actions) + sites.check_orders(trial, req.seat, actions) + produce.check_orders(trial, req.seat, actions)
        if errors:
            raise Refused(sorted(errors, key=lambda e: e[0]))
        ctx.game.orders[req.seat] = actions
        return True


@register("buy")
class Buy(Block):
    """A purchase before the first round, from a pool of points: units, and payments toward modifiers.
    Data: pool, units (types for sale), levels (of modifiers that may be paid for)."""
    needs = ("pool", "units", "levels")

    def run(self, ctx) -> bool:
        if not ctx.game.work.get("asked"):
            ctx.game.work["asked"] = True
            for s in ctx.acting():
                if ctx.step["pool"] in s.points:
                    ctx.ask(s.id, "buy", default=[{"do": "buy"}], points=s.points[ctx.step["pool"]])
        return not ctx.game.requests

    def answer(self, ctx, req, actions) -> bool:
        from gamekit.engine import Refused
        from . import produce
        if len(actions) != 1 or actions[0].get("do") != "buy":
            raise Refused("one buy action, please")
        a, seat = actions[0], ctx.game.seat(req.seat)
        units, pay = dict(a.get("units", {})), dict(a.get("pay", {}))
        items = ctx.pack.blocks["produce"]["upgrades"]
        bad = [f"{t} is not for sale" for t in units if t not in ctx.step["units"]]
        bad += [f"unknown {m!r}" for m in pay if m not in items]
        bad += ["amounts must be whole numbers, 0 or more" for n in [*units.values(), *pay.values()] if not isinstance(n, int) or n < 0]
        bad += [f"{t} cannot be built yet" for t, n in units.items() if n and t in ctx.step["units"] and ctx.pack.units[t].get("requires") not in (None, *seat.mods)]
        bad += [f"{m} cannot be paid for yet" for m in pay if m in items and items[m]["level"] not in ctx.step["levels"]]
        bad += [f"you already have {m}" for m in pay if m in seat.mods]
        bad += [f"{m} cannot be paid for yet" for m in pay if m in items and items[m]["level"] in ctx.step["levels"] and not produce.is_open(ctx, seat.id, m)]
        if bad:
            raise Refused(bad)
        total = sum(produce.unit_price(ctx.pack, t, n) for t, n in units.items()) + sum(pay.values())
        if total > seat.points[ctx.step["pool"]]:
            raise Refused(f"that costs {total}; you have {seat.points[ctx.step['pool']]}")
        for m, n in pay.items():
            if n:
                paid = seat.banked.get(m, 0) + n
                if paid >= produce.upgrade_price(ctx.pack, items, seat.mods, m):
                    seat.mods.append(m)
                    seat.banked.pop(m, None)
                else:
                    seat.banked[m] = paid
        from .travel import default_name
        for t in ctx.step["units"]:
            n = units.get(t, 0)
            if n:
                g = next((g for g in ctx.game.groups_of(seat.id) if g.pos is None and list(g.units) == [t]), None)
                if g:
                    g.units[t] += n
                else:
                    gid = ctx.game.new_group_id(seat.id)
                    ctx.game.groups[gid] = Group(gid, seat.id, {t: n}, name=default_name(ctx, seat.id, {t: n}), box=str(seat.entry))
        seat.points[ctx.step["pool"]] = 0
        return True


@register("standing")
class Standing(Block):
    """Applies changes to standing orders: a seat's own, or overrides for one of its groups. Runs again after movement
    ("late") for groups that were made this round.
    Data: seat_keys, group_keys, choices {key: how to check it}."""
    needs = ("seat_keys", "group_keys")

    def run(self, ctx) -> bool:
        late = bool(ctx.step.get("late"))
        done = ctx.game.marks.setdefault("standing_done", {})
        if not late:
            done.clear()
        for sid in sorted(ctx.game.orders):
            for i, a in enumerate(ctx.game.orders[sid]):
                if a["do"] != "standing":
                    continue
                key, gid = f"{sid}:{i}", a.get("group")
                if late and (gid is None or done.get(key)):
                    continue
                g = ctx.game.groups.get(gid) if gid else None
                if gid is not None and (g is None or g.owner != sid):
                    if late:
                        ctx.emit("order_rejected", seat=sid, index=i, reason=f"standing order for group {gid!r}: no such group of yours")
                    continue
                done[key] = True
                err = check_standing(ctx, a)
                if err:
                    if not late:
                        ctx.emit("order_rejected", seat=sid, index=i, reason=err)
                    continue
                target = g.standing if g is not None else ctx.game.seat(sid).standing
                for k in ctx.step["group_keys"] if g is not None else ctx.step["seat_keys"]:
                    v = a.get(k)
                    if g is not None and v == "default":
                        target.pop(k, None)
                    elif v is not None:
                        target[k] = v
        if late:
            ctx.game.marks.pop("standing_done", None)
        return True


def check_standing(ctx, a: dict) -> str | None:
    step = ctx.pack.blocks["standing"]
    keys = step["group_keys"] if a.get("group") is not None else step["seat_keys"]
    for k, v in a.items():
        if k in ("do", "group") or v is None:
            continue
        if k not in keys:
            return f"{k} cannot be set here"
        if a.get("group") is not None and v == "default":
            continue
        if k in step.get("places", []):
            if v not in ctx.map.pos:
                return f"no site called {v!r}"
            continue
        ok = step.get("choices", {}).get(k)
        if isinstance(ok, list) and v not in ok:
            return f"{k} must be one of {ok}"
        if isinstance(ok, dict) and (not isinstance(v, dict) or not set(v) <= set(ok["parts"])):
            return f"{k} must have the parts {ok['parts']}"
    return None


def standing_of(game, sid: str, gid: str | None = None) -> dict:
    """A seat's standing orders, with one group's overrides on top."""
    st, g = game.seat(sid).standing, game.groups.get(gid) if gid else None
    return {**st, **g.standing} if g is not None and g.standing else st


@register("eliminate")
class Eliminate(Block):
    """A seat with no groups and no settled sites is out."""

    def run(self, ctx) -> bool:
        for s in ctx.game.seats:
            if s.status == "active" and not ctx.game.groups_of(s.id) and not ctx.game.settled(s.id):
                s.status = "out"
                ctx.emit("seat_out", seat=s.id, seats=sorted({s.id} | {q.id for q in ctx.game.seats if s.id in q.met}))
        return True


@register("meet")
class Meet(Block):
    """Seats meet when they share a site, or appear together in certain events of this round.
    Data: events {event type: [fields that name seats]}."""

    def run(self, ctx) -> bool:
        g = ctx.game
        present: dict[str, set[str]] = {}
        blind: dict[str, set] = {}                         # site -> (who does not see whom)
        for x in g.groups.values():
            if x.site and not cloak.veiled(ctx, x):
                present.setdefault(x.site, set()).add(x.owner)
        for s in g.top_sites():
            for p in g.parts(s):
                if p.owner:
                    if tricked := foresight.fooled(ctx, p):
                        blind.setdefault(s.id, set()).update((sid, p.owner) for sid in tricked if not foresight.in_sight(ctx, sid, p.owner, s.id))
                    present.setdefault(s.id, set()).update({p.owner} | ({p.holder} if p.holder else set()))
        for site, who in sorted(present.items()):
            self._all(ctx, sorted(set(who) - {NOBODY}), site, blind.get(site, ()))
        for site, who, *only in g.marks.pop("met_in", []):
            self._all(ctx, [w for w in who if w != NOBODY], site, {(who[1], who[0])} if only else ())
        return True

    @staticmethod
    def _all(ctx, who, site, blind=()):
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                for x, y in ((a, b), (b, a)):
                    s = ctx.game.seat(x)
                    if y not in s.met and (x, y) not in blind:
                        s.met.append(y)
                        s.met_at[y] = {"turn": ctx.game.round, "site": site}
                        ctx.emit("contact", seat=x, other=y, site=site)


def let_go(ctx, p, how: str, by: str | None = None) -> None:
    """Tell a seat that it no longer holds this captured part: "left" (it goes back to its owner), "taken" (by another) or "empty" (nobody
    lives there any more). Call it while the part still names its holder. Who took it is told only to those who know that seat."""
    if p.holder is None or p.holder not in {s.id for s in ctx.game.seats}:
        return
    known = by is not None and by in ctx.game.seat(p.holder).met
    ctx.emit("hold_lost", seat=p.holder, site=p.parent, part=p.index, owner=p.owner, how=how, **({"by": by} if known else {}))


def met_in(ctx, site: str, *who: str, secretly: bool = False) -> None:
    """Remember that these seats met in an event, for the "meet" step (the first named hears of it first). `secretly`: of two, only the first knows it."""
    ctx.game.marks.setdefault("met_in", []).append([site, list(who), *[True] * secretly])


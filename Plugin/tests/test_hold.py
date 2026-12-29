"""A seat that held a captured colony and no longer does is told, and why."""
import pytest
from starfall import translate as tr
from starfall.blocks import barrage, fog, sites
from test_passages import E, far_apart, put, settle, step


def held(rules=()):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}, {"entry": 3}], seed=f"{3:032x}", options={"rules": list(rules)})
    g.round = 5
    g.groups.clear()
    a, _ = far_apart(g)
    p = settle(g, a, "p1", population=9)
    p.holder, p.held_since = "p2", 4
    return g, a, p


def told(ctx, sid):
    return [tr.event_to_old(e) for e in fog.report(ctx, sid, ctx.events) if e["type"] == "hold_lost"]


def upkeep(g):
    c = step(g, "upkeep")
    n = len(c.events)
    sites.Upkeep().run(c)
    c.events[:] = c.events[n:]
    return c


def test_no_warship_left():
    g, a, p = held()
    put(g, "x", "p2", {"scout": 1}, a)
    c = upkeep(g)
    e, = told(c, "p2")
    assert (e["star"], e["planet"], e["owner"], e["how"], p.holder) == (a, p.index, "p1", "left", None) and "by" not in e
    assert told(c, "p1") == told(c, "p3") == []


def test_still_there_is_not_told():
    g, a, p = held()
    put(g, "x", "p2", {"corvette": 1}, a)
    assert told(upkeep(g), "p2") == [] and p.holder == "p2"


@pytest.mark.parametrize("known", [True, False])
@pytest.mark.parametrize("siege", [True, False])
def test_taken_by_a_third(known, siege):
    """Who it was is told only if they have met."""
    g, a, p = held()
    put(g, "x", "p3", {"cruiser": 3}, a)
    g.seat("p2").met = ["p3"] if known else []
    if siege:
        c = step(g, "siege")
        barrage.Siege().run(c)
    else:
        c = upkeep(g)
    e, = told(c, "p2")
    assert p.holder == "p3" and e["how"] == "taken" and e.get("by") == ("p3" if known else None)
    assert told(c, "p3") == told(c, "p1") == []


def test_nobody_is_left():
    g, a, p = held()
    put(g, "x", "p2", {"corvette": 1}, a)
    p.stores["population"] = 0
    e, = told(upkeep(g), "p2")
    assert e["how"] == "empty" and p.owner is None


def test_a_free_colony_that_is_taken_has_no_holder_to_tell():
    g, a, p = held()
    p.holder = p.held_since = None
    put(g, "x", "p3", {"cruiser": 3}, a)
    c = step(g, "siege")
    barrage.Siege().run(c)
    assert p.holder == "p3" and not [e for e in c.events if e["type"] == "hold_lost"]

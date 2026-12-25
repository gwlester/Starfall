import pytest

from engine import ai, fleets, gamemap, orders, production, setup, turn
from engine.state import AI_LEVELS, Colony, Settings

M = gamemap.load("original")


def ai_game(levels, seed="ai", turns=44):
    seats = [setup.Seat(f"AI{i}", ai_level=l) for i, l in enumerate(levels)]
    g = setup.create_game(Settings(turns=turns), seats, seed=seed, game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, ai.opening_purchase(g, p.id))
    fleets.ensure_names(g)
    return g


def test_every_level_has_a_valid_opening_purchase():
    for level in AI_LEVELS:
        g = ai_game([level, "balanced"])
        assert g.player("p1").opening_done


@pytest.mark.parametrize("seed", ["a1", "a2", "a3"])
def test_four_ai_players_play_a_whole_game_with_only_valid_orders(seed):
    g = ai_game(list(AI_LEVELS), seed=seed)
    while g.phase != "finished":
        sets = {}
        for p in g.players:
            planned = ai._Planner(g, M, p.id).run()
            assert turn.validate_orders(g, M, p.id, orders.OrderSet(planned)) == [], (g.turn, p.id)
            prod = ai.production_order(g, M, p.id)
            if prod:
                assert production.validate(g, M, p.id, prod) == [], (g.turn, p.id)
            sets[p.id] = orders.OrderSet(planned + ([prod] if prod else []))
        turn.resolve_turn(g, M, sets)
    for p in g.players:
        assert g.colonies_of(p.id), f"{p.ai_level} founded no colony"


def test_the_ai_is_deterministic():
    def run():
        g = ai_game(["cowardly", "aggressive"], seed="det", turns=12)
        while g.phase != "finished":
            s = {}
            ai.fill_orders(g, M, s)
            turn.resolve_turn(g, M, s)
        return g.to_dict()
    assert run() == run()


def test_first_turn_splits_scouts_off_and_sends_everyone_in():
    g = ai_game(["balanced", "balanced"])
    os_ = ai.decide(g, M, "p1")
    splits = [o for o in os_.orders if isinstance(o, orders.SplitOrder)]
    assert sum(o.ships.get("scout", 0) for o in splits) >= 2
    assert len([o for o in os_.orders if isinstance(o, orders.MoveOrder)]) >= 4
    turn.resolve_turn(g, M, {"p1": os_})
    assert all(f.pos is not None for f in g.fleets_of("p1"))


def test_production_spends_the_colonys_ip_and_funds_research():
    g = ai_game(["balanced", "balanced"])
    star = g.systems["Canis"]
    from engine.state import Planet
    star.planets = [Planet("terran", 60, False)]
    star.explored_by = ["p1"]
    star.planets[0].colony = Colony(owner="p1", population=30)
    g.turn = 4
    prod = ai.production_order(g, M, "p1")
    assert production.validate(g, M, "p1", prod) == []
    e = prod.colonies[0]
    assert e["research"]
    ev = production.resolve_due(g, M, {"p1": orders.OrderSet([prod])})
    pe = next(x for x in ev if x["type"] == "production")
    assert pe["lost_ip"] <= 2


def test_standing_orders_follow_the_level():
    g = ai_game(["cowardly", "aggressive"])
    turn.resolve_turn(g, M, {p: ai.decide(g, M, p) for p in ("p1", "p2")})
    assert g.player("p1").standing["withdraw"] == {"mode": "rounds", "n": 1}
    assert g.player("p2").standing["withdraw"] == {"mode": "ratio", "ratio": 5.0}


def test_fill_orders_skips_humans_and_inactive_ai():
    seats = [setup.Seat("H", user_id="u"), setup.Seat("A", ai_level="cautious"), setup.Seat("B", ai_level="random")]
    g = setup.create_game(Settings(), seats, seed="f", game_id="g")
    assert g.player("p3").ai_level in AI_LEVELS
    g.player("p3").status = "kicked"
    s = {}
    ai.fill_orders(g, M, s)
    assert set(s) == {"p2"}


@pytest.mark.parametrize("level", AI_LEVELS)
def test_computer_players_plan_within_the_research_cap(level):
    """Rule F: a colony with few people and many factories earns more than it may put into research."""
    g = setup.create_game(Settings(turns=44, scenario="space_gamer_2", optional_rules=["F_research_cap"]), [setup.Seat("A", ai_level=level), setup.Seat("B", ai_level="balanced")], seed="cap", game_id="g")
    c = next(pl.colony for _s, pl in g.colonies_of("p1"))
    c.population, c.factories, c.shield = 4, 60, True
    g.turn = production.PRODUCTION_EVERY
    row = production.status(g, M, "p1")["colonies"][0]
    assert row["ip"] > row["research_cap"]
    e = ai.production_order(g, M, "p1").colonies[0]
    assert 0 < sum(e["research"].values()) <= row["research_cap"]
    assert not production.validate(g, M, "p1", orders.ProductionOrder([e]))

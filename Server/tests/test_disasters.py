"""Random disasters (planned item 5; R36, R39)."""
from engine import ai, disasters, gamemap, production, rules, setup, turn, view
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game(freq="normal"):
    seats = [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")]
    g = setup.create_game(Settings(disasters=freq), seats, seed="dz", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    g.fleets.clear()
    return g


def star(g, name="Canis", pop=20, owner="p1", **kw):
    s = g.systems[name]
    s.planets = [Planet("terran", 60, colony=Colony(owner, pop, founded_turn=0, **kw))]
    return s


class Rolls:
    """Scripted dice: answers by the start of the purpose text, else a default."""
    def __init__(self, rng, script, default=99):
        self.script, self.default, self.real = script, default, rng.roll

    def __call__(self, n, purpose=""):
        for k, v in self.script.items():
            if purpose.startswith(k):
                return v(n, purpose) if callable(v) else v
        return min(self.default, n)


def test_off_does_nothing_and_medicine_only_with_disasters():
    g = game("off")
    star(g)
    assert disasters.end_of_turn(g, M) == []
    assert "sanitation" not in rules.game_research(g)
    g2 = game()
    assert rules.game_research(g2)["vaccines"]["track"] == "medicine"
    assert "medicine" in production.research_overview(g2, "p1")["tracks"]


def test_meteor_kills_two_and_a_factory_unless_stopped(monkeypatch):
    g = game()
    s = star(g, factories=3)
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"disaster Canis 0 t1 kind": 1, "disaster Canis 0 t1": 1}))
    ev = [e for e in disasters.end_of_turn(g, M) if e["type"] == "disaster"]
    assert ev[0]["kind"] == "meteor" and ev[0]["killed"] == 2 and s.planets[0].colony.factories == 2
    s.planets[0].colony.shield = True
    g.turn = 2
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"disaster Canis 0 t2 kind": 1, "disaster Canis 0 t2": 1}))
    ev = [e for e in disasters.end_of_turn(g, M) if e["type"] == "disaster"]
    assert ev[0]["stopped_by"] == "shield" and s.planets[0].colony.population == 18


def test_asteroid_halves_and_shield_quarters(monkeypatch):
    g = game()
    s = star(g, pop=40, factories=8, missile_bases=4)
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"disaster Canis 0 t1 kind": 95, "disaster Canis 0 t1": 1}))
    ev = [e for e in disasters.end_of_turn(g, M) if e["type"] == "disaster"][0]
    c = s.planets[0].colony
    assert ev["kind"] == "asteroid" and c.population == 20 and c.factories == 4 and c.missile_bases == 2


def test_flare_hits_unshielded_colonies_and_ships(monkeypatch):
    g = game()
    s = star(g, pop=20)
    g.fleets["x"] = Fleet("x", "p2", {"corvette": 6}, M.stars["Canis"].pos, "Canis")
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"disaster Canis 0 t1 kind": 80, "disaster Canis 0 t1 x": 1,
                                                     "disaster Canis 0 t1": 1}))
    ev = [e for e in disasters.end_of_turn(g, M) if e["type"] == "disaster"][0]
    assert ev["kind"] == "flare" and s.planets[0].colony.population == 15
    assert "x" not in g.fleets and ev["ships"] == {"p2": {"corvette": 6}}
    assert set(ev["participants"]) == {"p1", "p2"}


def test_plague_kills_each_turn_for_its_length_and_medicine_shortens_it():
    g = game()
    s = star(g, pop=30)
    c = s.planets[0].colony
    assert disasters.plague_length(3, 0) == 4 and disasters.plague_length(2, 4) == 1
    c.plague = {"level": 3, "left": 4}
    for t in range(1, 5):
        g.turn = t
        disasters.end_of_turn(g, M)
    assert c.population == 30 - 4 * 4 and c.plague is None
    g.player("p1").techs += list(disasters.MEDICINE)
    assert disasters.medicine(g, "p1") == 5


def test_plague_empties_a_colony_and_may_come_back(monkeypatch):
    g = game()
    s = star(g, pop=3)
    s.planets[0].colony.plague = {"level": 2, "left": 3}
    ev = disasters.end_of_turn(g, M)
    assert s.planets[0].colony is None and any(e["type"] == "colony_abandoned" for e in ev)
    assert g.extras["plague_sites"]["Canis#0"]["owner"] == "p1"
    g.turn = 3
    s.planets[0].colony = Colony("p1", 5, founded_turn=3)            # p1 lands again: 1 in 2
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"plague return Canis#0": 1, "plague return when": 2}))
    disasters.end_of_turn(g, M)
    assert s.planets[0].colony.plague_due == {"level": 2, "turn": 5} and "Canis#0" not in g.extras["plague_sites"]
    g.turn = 5
    disasters.end_of_turn(g, M)
    assert s.planets[0].colony.plague and s.planets[0].colony.plague["level"] == 2


def test_ships_leaving_a_plague_star_carry_it_once(monkeypatch):
    g = game()
    a = star(g, "Canis", pop=30)
    a.planets[0].colony.plague = {"level": 2, "left": 5}
    b = star(g, "Indi", pop=20, owner="p2")
    g.fleets["f"] = Fleet("f", "p1", {"scout": 1}, M.stars["Canis"].pos, "Canis")
    disasters.end_of_turn(g, M)
    assert g.extras["at_plague"]["f"] == ["Canis", 2]
    g.turn = 2
    f = g.fleets["f"]
    f.at, f.pos = "Indi", M.stars["Indi"].pos                          # it moved to another race's colony: 1 in 10
    monkeypatch.setattr(g.rng, "roll", Rolls(g.rng, {"plague spread f Indi": 1}))
    ev = disasters.end_of_turn(g, M)
    assert b.planets[0].colony.plague and any(e.get("how") == "ships" for e in ev) and f.plague == 0


def test_a_whole_game_runs_with_disasters_often():
    seats = [setup.Seat(f"A{i}", ai_level=l) for i, l in enumerate(["aggressive", "balanced", "cautious"])]
    g = setup.create_game(Settings(disasters="often"), seats, seed="dis", game_id="d")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, ai.opening_purchase(g, p.id))
    g.phase = "orders"
    kinds = set()
    while g.phase != "finished":
        os_ = {}
        ai.fill_orders(g, M, os_)
        for e in turn.resolve_turn(g, M, os_):
            if e["type"] == "disaster":
                kinds.add(e["kind"])
        view.player_view(g, M, "p1")
    assert len(kinds) >= 3

from collections import Counter

from engine import exploration, gamemap, hexgrid, movement, orders, setup
from engine.state import Colony, Fleet, Settings

H = hexgrid.parse
L = hexgrid.label
M = gamemap.load("original")


def new_game(n=2, seed="ex-seed", **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed=seed, game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    g.fleets.clear()
    return g


def arrive(g, fid, owner, ships, star_name):
    s = M.star_by_name(star_name)
    f = Fleet(fid, owner, dict(ships), L(s.hex), arrived_turn=g.turn)
    g.fleets[fid] = f
    return f


def test_first_exploration_draws_card_and_reveals_planets():
    g = new_game()
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")  # yellow
    before = len(g.decks["yellow"])
    ev = exploration.explore(g, M)
    assert len(ev) == 1 and ev[0]["type"] == "explored" and ev[0]["card_drawn"] and ev[0]["first_time"]
    assert len(g.decks["yellow"]) == before - 1
    s = g.systems["Canis"]
    assert s.planets is not None and s.card_id.startswith("yellow-") and s.explored_by == ["p1"]
    assert ev[0]["planets"] == [{"type": p.type, "capacity": p.capacity, "mineral_rich": p.mineral_rich} for p in s.planets]


def test_second_explorer_sees_the_same_planets_no_new_card():
    g = new_game()
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")
    exploration.explore(g, M)
    deck = len(g.decks["yellow"])
    g.turn += 1
    arrive(g, "b", "p2", {"corvette": 1}, "Canis")
    ev = exploration.explore(g, M)
    assert len(g.decks["yellow"]) == deck
    e = [x for x in ev if x["player"] == "p2"][0]
    assert not e["card_drawn"] and e["first_time"]
    assert Counter(g.systems["Canis"].explored_by) == {"p1": 1, "p2": 1}


def test_same_turn_two_explorers_one_card():
    g = new_game()
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")
    arrive(g, "b", "p2", {"corvette": 1}, "Canis")
    deck = len(g.decks["yellow"])
    ev = exploration.explore(g, M)
    assert len(g.decks["yellow"]) == deck - 1
    assert [e["card_drawn"] for e in ev] == [True, False]
    assert ev[0]["planets"] == ev[1]["planets"]
    # each sees the other as a contact
    assert ev[0]["contacts"]["ships"][0]["owner"] == "p2"
    assert ev[1]["contacts"]["ships"][0]["owner"] == "p1"


def test_unescorted_unarmed_ships_run_risk_and_rolls_are_logged():
    g = new_game()
    arrive(g, "a", "p1", {"scout": 30}, "Canis")
    ev = exploration.explore(g, M)
    lost = ev[0]["lost"]["scout"]
    assert 0 < lost < 30                       # about 1/6 expected
    assert g.fleets["a"].ships["scout"] == 30 - lost
    risk_rolls = [r for r in g.rng.log if r[1].startswith("explore risk")]
    assert len(risk_rolls) == 30 and sum(1 for r in risk_rolls if r[3] == 1) == lost


def test_warship_escort_protects_unarmed_ships():
    g = new_game()
    arrive(g, "a", "p1", {"scout": 30, "corvette": 1}, "Canis")
    ev = exploration.explore(g, M)
    assert ev[0]["lost"] == {} and g.fleets["a"].ships["scout"] == 30
    assert not [r for r in g.rng.log if r[1].startswith("explore risk")]


def test_escort_in_another_fleet_in_same_hex_also_protects():
    g = new_game()
    arrive(g, "a", "p1", {"transport": 20}, "Canis")
    arrive(g, "w", "p1", {"corvette": 1}, "Canis")
    ev = exploration.explore(g, M)
    assert all(e["lost"] == {} for e in ev)


def test_no_risk_after_successful_exploration():
    g = new_game()
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")
    exploration.explore(g, M)
    g.turn += 1
    arrive(g, "b", "p1", {"scout": 30}, "Canis")
    ev = exploration.explore(g, M)
    e = [x for x in ev if x["type"] == "explored"][0]
    assert e["lost"] == {} and not e["first_time"] and g.fleets["b"].ships["scout"] == 30


def test_all_ships_lost_means_no_planets_learned():
    g = new_game()
    arrive(g, "a", "p1", {"scout": 1}, "Canis")
    # find a seed where the single scout dies
    for i in range(200):
        g = new_game(seed=f"die-{i}")
        arrive(g, "a", "p1", {"scout": 1}, "Canis")
        ev = exploration.explore(g, M)
        if ev[0]["type"] == "exploration_failed":
            assert "a" not in g.fleets
            assert g.systems["Canis"].planets is None and g.systems["Canis"].explored_by == []
            assert ev[0]["lost"] == {"scout": 1}
            break
    else:
        raise AssertionError("no failing seed found")


def test_skip_explore_order_and_stationary_ships_do_not_explore():
    g = new_game()
    arrive(g, "a", "p1", {"scout": 5}, "Canis")
    skips = exploration.collect_skips(g, M, {"p1": orders.OrderSet([orders.SkipExploreOrder([L(M.star_by_name("Canis").hex), "A1"])])})
    assert skips == {"p1": {L(M.star_by_name("Canis").hex)}}
    assert exploration.explore(g, M, skips) == []
    assert g.systems["Canis"].planets is None
    # a fleet that arrived on an earlier turn does not explore either
    g.fleets["a"].arrived_turn = g.turn - 1
    assert exploration.explore(g, M) == []


def test_passing_through_does_not_explore():
    g = new_game()
    s = M.star_by_name("Canis")
    ring = hexgrid.neighbors(s.hex)
    g.player("p1").techs += ["unlimited_ship_communication", "speed_8"]
    g.fleets["m"] = Fleet("m", "p1", {"scout": 1}, L(ring[0]))
    far = max(ring, key=lambda h: hexgrid.distance(ring[0], h))
    ev = movement.resolve_movement(g, M, {"p1": orders.OrderSet([orders.MoveOrder("m", L(far), [L(s.hex), L(far)])])})
    assert g.fleets["m"].hex == L(far)
    assert g.fleets["m"].arrived_turn == g.turn
    assert exploration.explore(g, M) == []   # ended in a plain hex


def test_contacts_report_enemy_ships_and_colonies():
    g = new_game()
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")
    exploration.reveal_system(g, g.systems["Canis"])
    g.systems["Canis"].planets[0].colony = Colony("p2", 12, factories=5, shield=True)
    arrive(g, "e", "p2", {"corvette": 2, "scout": 1}, "Canis")
    g.fleets["e"].arrived_turn = g.turn - 1   # sitting there already
    ev = exploration.explore(g, M)
    c = ev[0]["contacts"]
    assert c["ships"] == [{"owner": "p2", "ships": {"corvette": 2, "scout": 1}, "task_force": False}]
    assert c["colonies"] == [{"owner": "p2", "planet": 0, "shield": True}]   # no size or factories


def test_sightings_tell_colony_owner_about_passing_enemies():
    g = new_game()
    s = M.star_by_name("Canis")
    exploration.reveal_system(g, g.systems["Canis"])
    g.systems["Canis"].planets[0].colony = Colony("p2", 5)
    g.fleets["x"] = Fleet("x", "p1", {"scout": 2}, L(s.hex), arrived_turn=g.turn)
    sig = exploration.sightings(g, [{"type": "move", "fleet": "x", "from": "A1", "to": L(s.hex)}])
    assert sig == [{"type": "sighting", "player": "p2", "hex": L(s.hex), "star": "Canis",
                    "fleet_owner": "p1", "ships": {"scout": 2}}]
    # an owner is not told about their own ships
    g.fleets["x"].owner = "p2"
    assert exploration.sightings(g, [{"type": "move", "fleet": "x", "from": "A1", "to": L(s.hex)}]) == []


def test_random_source_generates_systems_by_tables():
    g = new_game(star_source="random", seed="rnd")
    counts, types = Counter(), Counter()
    for color in ("yellow", "red", "blue", "green", "orange"):
        for i in range(60):
            for p in exploration.generate_planets(g, color):
                types[(color, p.type)] += 1
                assert p.capacity in (10, 20, 30, 40, 50, 60, 70, 80)
            counts[color] += 1
    assert types[("yellow", "terran")] > types[("blue", "terran")] == 0
    assert types[("blue", "barren")] > 0
    # exploring with the random source needs no deck
    arrive(g, "a", "p1", {"corvette": 1}, "Canis")
    ev = exploration.explore(g, M)
    assert ev[0]["type"] == "explored" and g.decks == {}


def test_deterministic():
    def go():
        g = new_game(seed="same")
        arrive(g, "a", "p1", {"scout": 12}, "Canis")
        arrive(g, "b", "p2", {"scout": 12}, "Canis")
        exploration.explore(g, M)
        return g.to_dict()

    assert go() == go()

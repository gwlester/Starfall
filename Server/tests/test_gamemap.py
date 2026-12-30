from collections import Counter

from board import gamemap, mapcheck, space


def test_the_standard_map():
    m = gamemap.load()
    assert (m.id, m.name, m.max_players, len(m.stars)) == ("frontier", "The Frontier", 4, 54) and set(m.entries) == {1, 2, 3, 4}
    assert Counter(s.color for s in m.stars.values()) == {"red": 16, "yellow": 13, "green": 10, "orange": 8, "blue": 7}
    assert m.guarded == "Fomalhaut" and all(m.stars[h].color == "yellow" for h in m.home_stars.values()) and len(set(m.home_stars.values())) == 4
    assert mapcheck.check(gamemap.load_dict())["ok"]


def test_it_is_fair_enough():
    """From every entry point about as many stars are near, and every home star has neighbours to settle."""
    m = gamemap.load()
    near = [sum(space.dist(e, s.pos) <= 10 for s in m.stars.values()) for e in m.entries.values()]
    assert max(near) - min(near) <= 2
    for h in m.home_stars.values():
        assert sum(space.dist(m.stars[h].pos, s.pos) <= 6 for s in m.stars.values()) >= 4                    # (itself too)


def test_the_first_steps_of_the_lessons_fit_it():
    m = gamemap.load()
    far = lambda n: space.path_length(m.obstacles.route(m.stars["Scorpii"].pos, m.stars[n].pos))              # noqa: E731
    assert m.home_stars[1] == "Scorpii" and far("Barnard") <= 3 and 3 < far("Kruger") <= 6 and 3 < far("Hamal") <= 6


def test_stars_by_name_and_place():
    m = gamemap.load()
    s = m.star_by_name("Fomalhaut")
    assert m.star_near((s.pos[0] + 0.1, s.pos[1])) is s and m.star_near((s.pos[0] + 0.3, s.pos[1] + 0.9)) is None


def test_the_map_before_it_is_gone():
    assert "original" not in gamemap.builtin_ids() and gamemap.builtin_ids()[0] == "frontier"


def test_no_star_or_entry_point_is_in_a_cloud():
    m = gamemap.load()
    assert m.clouds and not any(m.in_cloud(s.pos) for s in m.stars.values()) and not any(m.in_cloud(e) for e in m.entries.values())

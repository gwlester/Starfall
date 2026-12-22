from collections import Counter

from engine import gamemap, space


def test_original_map_loads():
    m = gamemap.load("original")
    assert len(m.stars) == 54
    assert Counter(s.color for s in m.stars.values()) == {
        "yellow": 15, "red": 15, "orange": 9, "green": 8, "blue": 7,
    }
    assert len(m.clouds) == 8
    assert sum(len(c.centers) for c in m.clouds) == 63
    assert set(m.entries) == {1, 2, 3, 4}


def test_known_stars_and_coordinates():
    m = gamemap.load("original")
    assert m.star_by_name("Kapteyn").color == "red"
    assert m.star_by_name("Mizar").color == "blue"
    # Draconis is on hex Q11: column index 16 -> x = 0, even column row 11 -> y = 0 (the center of the map)
    assert m.star_by_name("Draconis").pos == (0.0, 0.0)
    assert m.star_near((0.1, 0.1)).name == "Draconis"
    assert m.star_near((0.3, 0.9)) is None


def test_neighbouring_hexes_are_one_unit_apart():
    a, b = space.hex_center(16, 11), space.hex_center(17, 10)       # adjacent on the original board
    assert abs(space.dist(a, b) - 1.0) < 1e-9
    assert abs(space.dist(space.hex_center(16, 11), space.hex_center(16, 12)) - 1.0) < 1e-9


def test_some_stars_sit_inside_clouds():
    """On the original map several stars are inside clouds (e.g. Sirius)."""
    m = gamemap.load("original")
    inside = {s.name for s in m.stars.values() if m.in_cloud(s.pos)}
    assert {"Sirius", "Mizar", "Deneb", "Vega", "Pherda", "Altair", "Zosca"} == inside
    assert not any(m.in_cloud(e) for e in m.entries.values())


def test_entry_points_have_a_star_nearby():
    m = gamemap.load("original")
    for e in m.entries.values():
        assert min(space.dist(e, s.pos) for s in m.stars.values()) <= 6

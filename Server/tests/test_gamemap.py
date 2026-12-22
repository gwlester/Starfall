from collections import Counter

from engine import gamemap, hexgrid


def test_original_map_loads():
    m = gamemap.load("original")
    assert len(m.stars) == 54
    assert Counter(s.color for s in m.stars.values()) == {
        "yellow": 15, "red": 15, "orange": 9, "green": 8, "blue": 7,
    }
    assert len(m.clouds) == 63
    assert m.entry_hexes == {
        1: hexgrid.parse("FF20"), 2: hexgrid.parse("A21"),
        3: hexgrid.parse("A1"), 4: hexgrid.parse("FF1"),
    }


def test_known_stars():
    m = gamemap.load("original")
    assert m.star_by_name("Draconis").hex == hexgrid.parse("Q11")
    assert m.star_by_name("Kapteyn").color == "red"
    assert m.star_by_name("Mizar").color == "blue"
    assert m.is_star(hexgrid.parse("Q11"))
    assert not m.is_star(hexgrid.parse("A1"))


def test_some_stars_sit_inside_clouds():
    """On the original map several stars are inside cloud hexes (e.g. Sirius)."""
    m = gamemap.load("original")
    inside = {s.name for s in m.stars.values() if s.hex in m.clouds}
    assert {"Sirius", "Mizar", "Deneb", "Vega", "Pherda", "Altair", "Zosca"} == inside
    assert not (m.clouds & set(m.entry_hexes.values()))


def test_start_positions_are_symmetric_enough():
    """Each entry hex has a star within 6 hexes (sanity check on extraction)."""
    m = gamemap.load("original")
    for e in m.entry_hexes.values():
        assert min(hexgrid.distance(e, s) for s in m.stars) <= 6

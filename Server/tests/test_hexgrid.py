import json

import pytest

from engine import hexgrid
from engine.hexgrid import Hex


def test_parse_and_label_roundtrip():
    for lab in ["A1", "B1", "Z20", "AA9", "FF20", "A21", "FF1"]:
        assert hexgrid.label(hexgrid.parse(lab)) == lab


@pytest.mark.parametrize("bad", ["", "A0", "B21", "A22", "GG1", "1A", "a1", "FF21"])
def test_bad_labels_rejected(bad):
    with pytest.raises(ValueError):
        hexgrid.parse(bad)


def test_hex_counts():
    # 16 even columns x 21 + 16 odd columns x 20
    assert len(hexgrid.all_hexes()) == 16 * 21 + 16 * 20


def test_axial_roundtrip():
    for h in hexgrid.all_hexes():
        assert hexgrid.from_axial(*hexgrid.to_axial(h)) == h


def test_neighbors_match_map_file_definition():
    """Neighbor rule must equal the offsets recorded in the extracted map file."""
    from engine.gamemap import DATA_DIR

    grid = json.load(open(DATA_DIR / "maps" / "original.json"))["grid"]
    for h in hexgrid.all_hexes():
        offs = grid["neighbors_even_column" if h.col % 2 == 0 else "neighbors_odd_column"]
        expect = {Hex(h.col + dc, h.row + dr) for dc, dr in offs}
        expect = {n for n in expect if hexgrid.is_valid(n)}
        assert set(hexgrid.neighbors(h)) == expect, hexgrid.label(h)


def test_neighbors_symmetric_and_counts():
    for h in hexgrid.all_hexes():
        ns = hexgrid.neighbors(h)
        assert 2 <= len(ns) <= 6
        for n in ns:
            assert h in hexgrid.neighbors(n)
    assert len(hexgrid.neighbors(hexgrid.parse("L10"))) == 6


def test_distance_basics():
    a = hexgrid.parse("A1")
    assert hexgrid.distance(a, a) == 0
    for n in hexgrid.neighbors(a):
        assert hexgrid.distance(a, n) == 1
    # Straight down a column is one hex per row.
    assert hexgrid.distance(hexgrid.parse("A1"), hexgrid.parse("A21")) == 20
    # Entry hexes 1 and 3 are at opposite corners: 31 columns apart.
    assert hexgrid.distance(hexgrid.parse("A1"), hexgrid.parse("FF1")) >= 31


def test_distance_matches_bfs():
    from engine.pathfinding import shortest_distance

    src = hexgrid.parse("L10")
    for h in hexgrid.all_hexes():
        assert shortest_distance(src, h) == hexgrid.distance(src, h)

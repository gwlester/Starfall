from collections import Counter

import pytest

from engine.rng import GameRng


@pytest.fixture(autouse=True)
def _keep_rolls(monkeypatch):
    monkeypatch.setattr(GameRng, "KEEP_LOG", True)          # rolls are not logged in play; these tests look at them


def test_deterministic_and_resumable():
    a = GameRng("seed1")
    first = [a.roll(6, "t") for _ in range(20)]
    b = GameRng("seed1")
    assert [b.roll(6) for _ in range(20)] == first
    # resume from saved state
    c = GameRng("seed1")
    [c.roll(6) for _ in range(10)]
    d = GameRng.from_dict(c.to_dict())
    assert [d.roll(6) for _ in range(10)] == first[10:]


def test_different_seeds_differ():
    xs = [GameRng("a").roll(1000), GameRng("b").roll(1000), GameRng("c").roll(1000)]
    assert len(set(xs)) > 1


def test_roll_range_and_fairness():
    r = GameRng("fair")
    counts = Counter(r.roll(6) for _ in range(6000))
    assert set(counts) == {1, 2, 3, 4, 5, 6}
    assert all(800 < v < 1200 for v in counts.values())


def test_log_records_rolls():
    r = GameRng("x")
    r.roll(6, "explore risk")
    assert r.log[0][1:] == ["explore risk", 6, r.log[0][3]]
    assert 1 <= r.log[0][3] <= 6


def test_shuffle_is_permutation_and_deterministic():
    items = list(range(30))
    s1 = GameRng("s").shuffle(items)
    assert sorted(s1) == items and s1 != items
    assert GameRng("s").shuffle(items) == s1


def test_rolls_are_not_stored():
    r = GameRng("s")
    r.roll(6, "x")
    assert r.to_dict() == {"seed": "s", "counter": 1}
    assert GameRng.from_dict({"seed": "s", "counter": 1, "log": [[0, "x", 6, 3]]}).log == []

"""The rules do what they did when they were checked, turn by turn, against the server that ran Starfall until 2026: dice, positions, events and
every player's view, in whole games and in odd positions. `recorded.json` holds a short mark of each turn. A rule that is changed on purpose
changes marks: look at what changed, then write them again (Plugin/tools/record.py)."""
import json
from pathlib import Path

import pytest
from games import ODD, WHOLE, odd, whole

HAVE = json.loads((Path(__file__).parent / "recorded.json").read_text())


def first_difference(a, b):
    return next((i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y), None if len(a) == len(b) else min(len(a), len(b)) + 1)


@pytest.mark.parametrize("name", WHOLE)
def test_whole_games(name):
    got = whole(**WHOLE[name])
    assert first_difference(got, HAVE["whole"][name]) is None and len(got) > 5


@pytest.mark.parametrize("name", ODD)
def test_odd_positions(name):
    assert first_difference(odd(**ODD[name]), HAVE["odd"][name]) is None

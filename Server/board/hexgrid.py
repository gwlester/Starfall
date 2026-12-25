"""Hex grid geometry for the Starfall map.

Flat-top hexes in columns. Column names are A..Z then AA, BB, CC, DD, EE, FF.
Even columns (index 0, 2, 4 ... = A, C, E ...) sit half a hex higher than odd
columns and have 21 rows; odd columns have 20 rows. Rows are numbered from 1.

A hex is addressed by its label ("L18") or as an (col, row) tuple; internally
we use axial coordinates (q, r) for distance and neighbor math.
"""
from __future__ import annotations

import re
from typing import NamedTuple

COLUMN_NAMES = [chr(ord("A") + i) for i in range(26)] + ["AA", "BB", "CC", "DD", "EE", "FF"]
COLUMN_INDEX = {name: i for i, name in enumerate(COLUMN_NAMES)}
NUM_COLUMNS = len(COLUMN_NAMES)
ROWS_EVEN_COLUMN = 21
ROWS_ODD_COLUMN = 20

_LABEL = re.compile(r"^([A-Z]{1,2})(\d{1,2})$")

# Axial neighbor offsets for flat-top hexes.
_AXIAL_DIRS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]


class Hex(NamedTuple):
    col: int  # 0-based column index
    row: int  # 1-based row


def rows_in_column(col: int) -> int:
    return ROWS_EVEN_COLUMN if col % 2 == 0 else ROWS_ODD_COLUMN


def is_valid(h: Hex) -> bool:
    return 0 <= h.col < NUM_COLUMNS and 1 <= h.row <= rows_in_column(h.col)


def parse(label: str) -> Hex:
    m = _LABEL.match(label)
    if not m or m.group(1) not in COLUMN_INDEX:
        raise ValueError(f"bad hex label {label!r}")
    h = Hex(COLUMN_INDEX[m.group(1)], int(m.group(2)))
    if not is_valid(h):
        raise ValueError(f"hex {label!r} is off the map")
    return h


def label(h: Hex) -> str:
    return f"{COLUMN_NAMES[h.col]}{h.row}"


def to_axial(h: Hex) -> tuple[int, int]:
    return h.col, h.row - (h.col - (h.col & 1)) // 2


def from_axial(q: int, r: int) -> Hex:
    return Hex(q, r + (q - (q & 1)) // 2)


def distance(a: Hex, b: Hex) -> int:
    aq, ar = to_axial(a)
    bq, br = to_axial(b)
    dq, dr = aq - bq, ar - br
    return max(abs(dq), abs(dr), abs(dq + dr))


def neighbors(h: Hex) -> list[Hex]:
    """Adjacent hexes that are on the map."""
    q, r = to_axial(h)
    out = []
    for dq, dr in _AXIAL_DIRS:
        n = from_axial(q + dq, r + dr)
        if is_valid(n):
            out.append(n)
    return out


def all_hexes() -> list[Hex]:
    return [Hex(c, r) for c in range(NUM_COLUMNS) for r in range(1, rows_in_column(c) + 1)]

"""Deterministic, serializable random numbers.

Rolls come from SHA-256(seed, counter), so a game can be resumed from its stored
(seed, counter) and replayed exactly. Every roll is appended to a log with its
purpose. The seed is generated with `secrets` at game creation and never leaves
the server.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field


def new_seed() -> str:
    return secrets.token_hex(16)


@dataclass
class GameRng:
    seed: str
    counter: int = 0
    log: list = field(default_factory=list)  # [counter, purpose, sides, result]

    def _next_u64(self) -> int:
        h = hashlib.sha256(f"{self.seed}:{self.counter}".encode()).digest()
        self.counter += 1
        return int.from_bytes(h[:8], "big")

    def roll(self, sides: int, purpose: str = "") -> int:
        """Uniform integer in 1..sides (rejection sampling, no modulo bias)."""
        if sides < 1:
            raise ValueError("sides must be >= 1")
        limit = (1 << 64) - ((1 << 64) % sides)
        while True:
            c = self.counter
            x = self._next_u64()
            if x < limit:
                result = x % sides + 1
                self.log.append([c, purpose, sides, result])
                return result

    def shuffle(self, items: list, purpose: str = "") -> list:
        """Fisher-Yates shuffle returning a new list."""
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.roll(i + 1, purpose) - 1
            out[i], out[j] = out[j], out[i]
        return out

    def choice(self, items: list, purpose: str = ""):
        return items[self.roll(len(items), purpose) - 1]

    def to_dict(self, with_log: bool = True) -> dict:
        return {"seed": self.seed, "counter": self.counter, "log": list(self.log) if with_log else []}

    @classmethod
    def from_dict(cls, d: dict) -> "GameRng":
        return cls(d["seed"], d["counter"], [list(x) for x in d.get("log", [])])

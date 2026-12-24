from __future__ import annotations

import eval7

class Variant:
    name = "holdem"

    def strength(self, hole: list[eval7.Card], board: list[eval7.Card]) -> int:
        return eval7.evaluate(list(hole) + list(board))

class LowWins(Variant):
    name = "low"
    def strength(self, hole: list[eval7.Card], board: list[eval7.Card]) -> int:
        return -eval7.evaluate(list(hole) + list(board))


HOLDEM = Variant()
VARIANTS = {v.name: v for v in (HOLDEM, LowWins())}

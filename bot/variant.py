from __future__ import annotations

import eval7

class Variant:
    name = "holdem"
    pick_before: str | None = None      # street before which both players make a secret pick
    naive_pick = None                   # the pick of a player who ignores the rule

    def strength(self, hole: list[eval7.Card], board: list[eval7.Card]) -> int:
        return eval7.evaluate(list(hole) + list(board))

    def showdown(self, hand0: list[eval7.Card], hand1: list[eval7.Card],
                 board: list[eval7.Card], picks: list | None = None) -> float:
        """Player 0's share of the pot: 1 (win), 0.5 (split) or 0 (loss)."""
        a, b = self.strength(hand0, board), self.strength(hand1, board)
        return 1.0 if a > b else 0.5 if a == b else 0.0

    def values(self, combos: list[tuple], board: list[eval7.Card]) -> list:
        return [self.strength(c, board) for c in combos]

    def pick(self, s, seat: int, villain_range: dict | None, rng):
        """The bot's secret pick, when the rule asks for one."""
        raise NotImplementedError

    def resolve(self, s) -> None:
        """Both picks are in s.picks: change the state if the rule needs it."""

class LowWins(Variant):
    name = "low"
    def strength(self, hole: list[eval7.Card], board: list[eval7.Card]) -> int:
        return -eval7.evaluate(list(hole) + list(board))


HOLDEM = Variant()
VARIANTS = {v.name: v for v in (HOLDEM, LowWins())}

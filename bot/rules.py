from __future__ import annotations

from functools import lru_cache

import eval7
from scipy.stats import rankdata

from bot.equity import ALL_COMBOS, equity_mc
from bot.variant import HOLDEM, LowWins, Variant


@lru_cache(maxsize=1000)
def middle_strength(board: tuple) -> int:
    values = sorted(eval7.evaluate([*c, *board]) for c in ALL_COMBOS[::26]
                    if c[0] not in board and c[1] not in board)
    return values[len(values) // 2]


class HighLow(Variant):
    name = "highlow"
    pick_before = "SHOWDOWN"
    naive_pick = "high"

    def showdown(self, hand0, hand1, board, picks=None) -> float:
        if picks is None:
            middle = middle_strength(tuple(board))
            picks = ["high" if self.strength(h, board) > middle else "low" for h in (hand0, hand1)]
        if picks[0] != picks[1]:
            return 0.5
        share = super().showdown(hand0, hand1, board)
        return share if picks[0] == "high" else 1 - share

    def values(self, combos, board) -> list:
        rank = rankdata(super().values(combos, board)) / len(combos)
        return list(abs(rank - 0.5))

    def pick(self, s, seat, villain_range, rng) -> str:
        p, _ = equity_mc(s.hole[seat], s.board, villain_range, n=300, rng=rng)
        return "high" if p > 0.5 else "low"


VARIANTS = {v.name: v for v in (HOLDEM, LowWins(), HighLow())}
from __future__ import annotations

import random

from bot.engine import Action, HandState
from bot.equity import ALL_COMBOS
from bot.opponent import OpponentModel, update_range
from bot.policy import *


class Bot:
    """Plays one seat. Call start_hand(), then act() on our turn and observe() on theirs."""

    def __init__(self, seat: int, params: PolicyParams = PolicyParams(),
                 rng: random.Random | None = None):
        self.seat = seat
        self.params = params
        self.rng = rng or random.Random()
        self.model = OpponentModel(seat = 1 - seat)
        self.villain_range: dict | None = None
    def start_hand(self) -> None:
        self.villain_range = None
        self.model.bets_seen.clear()

    def act(self, s: HandState) -> Action:
        choose = decide_ev if self.params.use_ev else decide
        return choose(s, self.params, self.rng, self.model, self.villain_range)

    def observe(self, s: HandState, a: Action) -> None:
        if self.villain_range is None:
            self.villain_range = {c: 1.0 for c in ALL_COMBOS}
        visible = s.hole[self.seat] + s.board
        update_range(self.villain_range, s, a, self.model, visible)
        self.model.observe(s, a)

    def end_hand(self, s: HandState) -> None:
        if s.folded is None:
            self.model.learn_from_showdown(s.hole[1-self.seat], s.variant)

    def pick(self, s: HandState) -> str:
        return s.variant.pick(s, self.seat, self.villain_range, self.rng)

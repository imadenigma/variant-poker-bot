from __future__ import annotations

import math
from dataclasses import dataclass, field
import eval7
from mypyc.primitives import tuple_ops
from scipy.stats import rankdata

from scipy.stats import beta as beta_dist
from bot.engine import Action, HandState, Move, Street, to_call
from bot.equity import preflop_equity


@dataclass
class BetaStat:
    # si f suit une loi beta(alpha,beta) de densite f^(alpha - 1) x (1-f)^(beta - 1) / B(alpha, beta)

    "bayesian estimate of how often something happens"
    alpha: float
    beta: float

    @classmethod
    def from_prior(cls, mean: float, strength: float = 10.0) -> BetaStat:
        return cls(alpha= mean * strength, beta = strength * (1-mean))

    def update(self, happened: bool) -> None:
        if happened:
            self.alpha += 1
        else :
            self.beta += 1

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    def prob_above(self, threshold: float) -> float:
        return float(beta_dist.sf(threshold, self.alpha, self.beta))


STAT_PRIORS = {
    "fold_to_bet": 0.45,
    "raise_vs_bet": 0.15,
    "bet_unopened": 0.40
}

@dataclass
class OpponentModel:
    seat: int
    prior_strength: float = 10.0
    stats: dict[tuple[str, Street], BetaStat] = field(default_factory=dict)

    def stat(self, name:str, street: Street) -> BetaStat:
        key = (name, street)
        if key not in self.stats:
            self.stats[key] = BetaStat.from_prior(STAT_PRIORS[name], self.prior_strength)
        return self.stats[key]

    def observe(self, s: HandState, a: Action) -> None:
        if s.to_act != self.seat:
            return
        if to_call(s) > 0:
            self.stat("fold_to_bet", s.street).update(a.move == Move.FOLD)
            self.stat("raise_vs_bet", s.street).update(a.move == Move.RAISE)
        else:
            self.stat("bet_unopened", s.street).update(a.move == Move.RAISE)

    def fold_rate(self, street: Street) -> float:
        return self.stat("fold_to_bet", street).mean

def strength_percentiles(combos: list[tuple], board: list[eval7.Card]) -> dict[tuple, float]:
    if not board:
        values = [preflop_equity(*c) for c in combos]
    else:
        values = [eval7.evaluate(list(c) + list(board)) for c in combos]
    ranks = rankdata(values, method='average')
    n = len(combos)
    return {c: (r-1) / (n-1) for c, r in zip(combos, ranks)}

def update_range(weights: dict[tuple, float], s: HandState, a: Action, model: OpponentModel, visible: list[eval7.Card], tau: float = 0.08) -> None:
    if a.move == Move.FOLD:
        return
    seen = set(visible)
    live = [c for c, w in weights.items() if w > 0 and not seen.intersection(c)]
    pct = strength_percentiles(live, list(s.board))

    def top(fraction: float, h: tuple) -> float:
        return 1 / (1 + math.exp(-(pct[h] - (1-fraction)) / tau))

    if to_call(s) > 0:
        if a.move == Move.RAISE:
            q = model.stat("raise_vs_bet", s.street).mean
            likelihood = lambda h: top(q, h)
        else:
            f = model.fold_rate(s.street)
            likelihood = lambda h: top(1 - f, h)
    else:
        b = model.stat("bet_unopened", s.street).mean
        if a.move == Move.RAISE:
            likelihood = lambda h: top(b, h)
        else:
            likelihood = lambda h: 1 - top(b, h)

    for c in weights:
        weights[c] = weights[c] * likelihood(c) if c in pct else 0.0
    total = sum(weights.values())
    for c in weights:
        weights[c] /= total





















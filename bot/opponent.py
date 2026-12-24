from __future__ import annotations

import math
from dataclasses import dataclass, field
import eval7
from scipy.stats import rankdata

from scipy.stats import beta as beta_dist
from bot.engine import Action, HandState, Move, Street, to_call
from bot.equity import ALL_COMBOS, preflop_equity
from bot.variant import *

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




def top_share(pct: float, fraction: float, tau: float = 0.08) -> float:
    return 1 / (1 + math.exp(-(pct - (1 - fraction)) / tau))

def bet_bucket(call: int, pot: int) -> int:
    size = call / (pot - call)
    return sum(size >= limit for limit in (0.6,1.1,2.2)) # Size class of a bet: 0 (small), 1 (about a pot), 2 (big) or 3 (huge)









@dataclass
class OpponentModel:
    seat: int
    prior_strength: float = 10.0
    stats: dict[tuple, BetaStat] = field(default_factory=dict)
    # share of their bets and raises that really mean a strong hand
    honesty: BetaStat = field(default_factory=lambda: BetaStat.from_prior(0.8))
    # their bets and raises in the current hand: (board, how often they do this)
    bets_seen: list[tuple] = field(default_factory=list)

    def stat(self, name:str, street: Street, bucket: int | None = None) -> BetaStat:
        key = (name, street, bucket)
        if key not in self.stats:
            self.stats[key] = BetaStat.from_prior(STAT_PRIORS[name], self.prior_strength)
        return self.stats[key]

    def observe(self, s: HandState, a: Action) -> None:
        if s.to_act != self.seat:
            return
        call = to_call(s)
        bucket = bet_bucket(call, s.pot + sum(s.bets)) if call > 0 else None
        if a.move == Move.RAISE:
            name = "raise_vs_bet" if call > 0 else "bet_unopened"
            self.bets_seen.append((list(s.board), self.stat(name, s.street, bucket).mean))
        if call > 0:
            for b in (bucket, None):
                self.stat("fold_to_bet", s.street, b).update(a.move == Move.FOLD)
                self.stat("raise_vs_bet", s.street, b).update(a.move == Move.RAISE)
        else:
            self.stat("bet_unopened", s.street).update(a.move == Move.RAISE)

    def fold_rate(self, street: Street) -> float:
        return self.stat("fold_to_bet", street).mean

    def learn_from_showdown(self, cards: list[eval7.Card], variant: Variant = HOLDEM) -> None:
        """Their cards are revealed: was each bet of this hand honest, or made with anything?

                Bayes with two explanations for a bet made with a hand at percentile x:
                honest (x comes from their top hands) or random (x can be anything).
        """
        for board, rate in self.bets_seen:
            live = [c for c in ALL_COMBOS if not set(c) & set(board)]
            pct = strength_percentiles(live, board, variant)
            x = next(pct[c] for c in live if set(c) == set(cards))
            p_honest = self.honesty.mean * top_share(x, rate) / rate
            p_random = (1 - self.honesty.mean) * 1.0
            r = p_honest / (p_random + p_honest)
            self.honesty.alpha += r
            self.honesty.beta += 1 - r
        self.bets_seen.clear()








def strength_percentiles(combos: list[tuple], board: list[eval7.Card], variant: Variant = HOLDEM) -> dict[tuple, float]:
    if not board:
        values = [preflop_equity(*c, variant) for c in combos]
    else:
        values = [variant.strength(c,board) for c in combos]
    ranks = rankdata(values, method='average')
    n = len(combos)
    return {c: (r-1) / (n-1) for c, r in zip(combos, ranks)}

def update_range(weights: dict[tuple, float], s: HandState, a: Action, model: OpponentModel,
                 visible: list[eval7.Card], tau: float = 0.08) -> None:
    """Bayes update of the opponent's range after they play `a`. Call it BEFORE apply(s, a).

    R'(h) is proportional to R(h) * P(a | h), where P(a | h) mixes two explanations:
    - honest: the action fits the hand (they bet their top hands, softened by `tau`);
    - random: they do it equally often with any hand, which tells us nothing.
    model.honesty, learned at showdown, is the weight of the first one.
    `visible`: the cards our bot can see (its hole cards + the board).
    """
    if a.move == Move.FOLD:
        return                                     # the hand is over: nothing to learn
    seen = set(visible)
    live = [c for c, w in weights.items() if w > 0 and not seen.intersection(c)]
    pct = strength_percentiles(live, list(s.board), s.variant)

    # Which share of their hands plays this way, and is it the strong end or the weak end?
    if to_call(s) > 0:                             # they faced a bet
        bucket = bet_bucket(to_call(s), s.pot + sum(s.bets))
        if a.move == Move.RAISE:
            rate = model.stat("raise_vs_bet", s.street, bucket).mean
        else:                                      # call: all but the hands they fold
            rate = 1 - model.stat("fold_to_bet", s.street, bucket).mean
        strong_end = True
    else:                                          # nobody had bet
        rate = model.stat("bet_unopened", s.street).mean
        strong_end = a.move == Move.RAISE          # a check comes from the weak end

    honesty = model.honesty.mean

    def likelihood(c: tuple) -> float:
        fits = top_share(pct[c], rate, tau)
        if strong_end:
            return honesty * fits + (1 - honesty) * rate
        return honesty * (1 - fits) + (1 - honesty) * (1 - rate)

    for c in weights:
        weights[c] = weights[c] * likelihood(c) if c in pct else 0.0
    total = sum(weights.values())
    for c in weights:                              # renormalise so weights never underflow
        weights[c] /= total





















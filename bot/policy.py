from __future__ import annotations

import random

from bot.engine import Action, HandState, Move, Street, legal_actions
from bot.equity import equity_mc, preflop_equity
from dataclasses import dataclass


def hero_equity(s: HandState, player: int, n: int = 2500, rng: random.Random | None = None) -> float:

    hole = s.hole[player]
    if s.street == Street.PREFLOP:
        return preflop_equity(*hole)
    eq, _ = equity_mc(hole, s.board, None, n=n, rng=rng)
    return eq

@dataclass(frozen=True)
class PolicyParams:
    value_bet_eq: float = 0.65
    raise_eq: float = 0.75
    call_margin: float = 0.03
    bet_fraction: float = 0.75
    bluff_freq: float = 0.10
    mc_samples: int = 2500


def raise_to(s: HandState, fraction: float) -> int | None:
    la = legal_actions(s)
    if la["min_raise_to"] is None:
        return None
    p = s.to_act
    pot_after_call = s.pot + sum(s.bets) + la["call"]
    target = s.bets[1-p] + round(fraction * pot_after_call)
    return max(la["min_raise_to"], min(la["max_raise_to"], target))

def decide(s: HandState, params: PolicyParams = PolicyParams(), rng: random.Random | None = None) -> Action:
    rng = rng or random.Random()
    p = s.to_act
    la = legal_actions(s)
    eq = hero_equity(s, p, n = params.mc_samples, rng=rng)
    size = raise_to(s, params.bet_fraction)
    if la["call"] > 0:
        pot = s.pot + sum(s.bets)
        needed = la["call"] / (pot + la["call"])
        if eq < needed + params.call_margin:
            return Action(Move.FOLD)
        if eq > params.raise_eq and size is not None:
            return Action(Move.RAISE, size)
        return Action(Move.CALL)

    if size is not None and (eq > params.value_bet_eq or rng.random() < params.bluff_freq):
        return Action(Move.RAISE, size)
    return Action(Move.CHECK)
























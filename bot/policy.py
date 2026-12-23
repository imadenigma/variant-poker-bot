from __future__ import annotations

import random

from bot.engine import Action, HandState, Move, Street, legal_actions
from dataclasses import dataclass

from bot.equity import equity_mc, preflop_equity
from bot.opponent import OpponentModel


def hero_equity(s: HandState, player: int, n: int = 2500,
                rng: random.Random | None = None,
                villain_range: dict | None = None) -> float:
    hole = s.hole[player]
    if villain_range is None and s.street == Street.PREFLOP:
        return preflop_equity(*hole)
    eq, _ = equity_mc(hole, s.board, villain_range=villain_range, n=n, rng=rng)
    return eq
@dataclass(frozen=True)
class PolicyParams:
    value_bet_eq: float = 0.55
    open_eq: float = 0.50
    raise_eq: float = 0.75
    call_margin: float = 0.03
    bet_fraction: float = 1.5
    bluff_freq: float = 0.10
    mc_samples: int = 2500
    exploit_confidence: float = 0.80  # change bluffing only when this sure about their fold rate
    max_bluff_freq: float = 0.35      # cap on bluffing, even against an opponent who folds a lot

def raise_to(s: HandState, fraction: float) -> int | None:
    la = legal_actions(s)
    if la["min_raise_to"] is None:
        return None
    p = s.to_act
    pot_after_call = s.pot + sum(s.bets) + la["call"]
    target = s.bets[1-p] + round(fraction * pot_after_call)
    return max(la["min_raise_to"], min(la["max_raise_to"], target))

def decide(s: HandState, params: PolicyParams = PolicyParams(),
           rng: random.Random | None = None, model: OpponentModel | None = None,
           villain_range: dict | None = None) -> Action:
    rng = rng or random.Random()
    p = s.to_act
    la = legal_actions(s)
    eq = hero_equity(s, p, n=params.mc_samples, rng=rng, villain_range=villain_range)
    size = raise_to(s, params.bet_fraction)
    if not s.history and size is not None and eq > params.open_eq:
        return Action(Move.RAISE, size)
    
    if la["call"] > 0:
        pot = s.pot + sum(s.bets)
        needed = la["call"] / (pot + la["call"])
        if eq < needed + params.call_margin:
            return Action(Move.FOLD)
        if eq > params.raise_eq and size is not None:
            return Action(Move.RAISE, size)
        return Action(Move.CALL)
    if size is not None:
        if eq > params.value_bet_eq or rng.random() < bluff_freq(s, size, params, model):
            return Action(Move.RAISE, size)
    return Action(Move.CHECK)


def bluff_freq(s: HandState, size: int, params: PolicyParams, model: OpponentModel | None = None) -> float:

    if model is None:
        return params.bluff_freq
    pot = s.pot + sum(s.bets)
    bet = size - s.bets[s.to_act] # chips the bluff puts at risk
    break_even = bet / (pot + bet) # a pure bluff wins if fold rate > b / (P + b)
    p_above = model.stat("fold_to_bet", s.street).prob_above(break_even)
    if p_above > params.exploit_confidence: # they fold too much: bluff more, but capped
        return params.max_bluff_freq
    if p_above < 1 - params.exploit_confidence: # they rarely fold: stop bluffing
        return 0.0
    return params.bluff_freq # not sure yet: keep the baseline























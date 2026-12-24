from __future__ import annotations

import random

from bot.engine import Action, HandState, Move, Street, legal_actions
from dataclasses import dataclass

from bot.equity import *
from bot.opponent import *

def hero_equity(s: HandState, player: int, n: int = 2500,
                rng: random.Random | None = None,
                villain_range: dict | None = None) -> float:
    hole = s.hole[player]
    if villain_range is None and s.street == Street.PREFLOP:
        return preflop_equity(*hole, s.variant)
    eq, _ = equity_mc(hole, s.board, villain_range, n=n, rng=rng, variant=s.variant)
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
    raise_margin: float = 0.15 # raise_ev: equity taken off when a bet is called (safety)
    use_ev: bool = True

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


def raise_ev(s: HandState, size: int, samples: list[tuple], pct: dict, params: PolicyParams,
             model: OpponentModel) -> float:
    # Expected chips from raising to `size`: they fold, or they call with their better hands
    p = s.to_act
    pot = s.pot + sum(s.bets)
    risk = size - s.bets[p]
    call = size - s.bets[1-p]
    bucket = bet_bucket(call, pot + risk)
    rate = 1 - model.stat("fold_to_bet", s.street, bucket).mean
    h = model.honesty.mean

    calls = [h * top_share(pct[combo], rate) + (1-h) * rate for combo, _ in samples]
    p_call = sum(calls) / len(samples)
    eq_called = sum(c * score for c, (_, score) in zip(calls, samples)) / sum(calls)
    ev_called = (eq_called - params.raise_margin) * (pot + risk + call) - risk
    return (1-p_call) * pot + p_call * ev_called

BET_SIZES = (0.33, 0.5, 0.75, 1, 1.5, 2.5, 1000)


def decide_ev(s: HandState, params: PolicyParams, rng: random.Random, model: OpponentModel, villain_range: dict | None = None) -> Action:
    p = s.to_act
    la = legal_actions(s)
    pot = s.pot + sum(s.bets)
    samples = sample_showdowns(s.hole[p], s.board, villain_range, params.mc_samples, rng, s.variant)
    eq = sum(score for _, score in samples) / len(samples)
    #without raising:
    if la["call"] > 0:
        best, best_ev = Action(Move.FOLD) , 0.0
        call_ev = (eq - params.call_margin) * (pot + la["call"]) - la["call"]
        if call_ev > 0:
            best, best_ev = Action(Move.CALL), call_ev
    else:
        best, best_ev = Action(Move.CHECK), eq * pot
    if la["min_raise_to"] is None:
        return best
    seen = set(s.hole[p] + s.board)
    weights = villain_range or dict.fromkeys(ALL_COMBOS, 1.0)
    live = [c for c, w in weights.items() if w > 0 and not seen.intersection(c)]
    pct = strength_percentiles(live, s.board, s.variant)
    for size in sorted({raise_to(s, f) for f in BET_SIZES}):
        ev = raise_ev(s, size, samples, pct, params, model)
        if ev > best_ev:
            best, best_ev = Action(Move.RAISE, size), ev
    return best

















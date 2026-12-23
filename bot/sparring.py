from __future__ import annotations

import random

from bot.engine import Action, HandState, Move, legal_actions
from bot.policy import PolicyParams, decide, raise_to

FAST = PolicyParams(mc_samples=300)      # fewer Monte Carlo samples - faster matches
PHASE3 = PolicyParams(value_bet_eq=0.65, open_eq=0.75, bet_fraction=0.75, mc_samples=300)

def caller(s: HandState, rng: random.Random) -> Action:
    return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK) # a bot that never folds and never raises

def folder(s: HandState, rng: random.Random) -> Action:
    """ Folds 70% of the time to a bet and never raises"""
    if legal_actions(s)["call"]:
        return Action(Move.FOLD if rng.random() < 0.7 else Move.CALL)
    return Action(Move.CHECK)

def maniac(s: HandState, rng: random.Random) -> Action:
    size = raise_to(s, 0.75)
    if size is not None and rng.random() < 0.6:
        return Action(Move.RAISE, size)
    return caller(s, rng)

def baseline(s: HandState, rng: random.Random) -> Action:
    return decide(s, PHASE3, rng)

SPARRING = {
    "baseline": baseline,
    "caller": caller,
    "folder": folder,
    "maniac": maniac
}
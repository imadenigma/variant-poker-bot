"""Tests for the baseline policy (phase 3). Run with:  python -m pytest -q"""
import math
import random

import eval7

from bot.engine import (Action, Move, Street, apply, is_terminal, legal_actions, new_hand,
                        payoffs)
from bot.policy import PolicyParams, decide, hero_equity, raise_to
from test_engine import random_action

FAST = PolicyParams(mc_samples=300)      # fewer Monte Carlo samples: keeps the tests quick


def C(text: str) -> list[eval7.Card]:
    return [eval7.Card(x) for x in text.split()]


def test_hero_equity_never_reads_opponent_cards():
    s = new_hand([200, 200], button=0, rng=random.Random(11))
    apply(s, Action(Move.CALL))
    apply(s, Action(Move.CHECK))                     # now on the flop
    before = hero_equity(s, 0, rng=random.Random(5))
    s.hole[1] = [s.deck[0], s.deck[1]]               # give the opponent different cards
    after = hero_equity(s, 0, rng=random.Random(5))
    assert before == after


def test_raise_to_is_always_legal():
    rng = random.Random(0)
    for i in range(500):
        s = new_hand([rng.randint(5, 400), rng.randint(5, 400)], button=i % 2, rng=rng)
        while not is_terminal(s):
            la = legal_actions(s)
            for fraction in (0.01, 0.5, 0.75, 1.0, 3.0):
                r = raise_to(s, fraction)
                if la["min_raise_to"] is None:
                    assert r is None
                else:
                    assert la["min_raise_to"] <= r <= la["max_raise_to"]
            apply(s, random_action(s, rng))


def test_decide_only_plays_legal_actions():
    rng = random.Random(1)
    for i in range(300):
        s = new_hand([rng.randint(5, 400), rng.randint(5, 400)], button=i % 2, rng=rng)
        while not is_terminal(s):
            apply(s, decide(s, FAST, rng))           # apply() raises ValueError if illegal


def test_folds_junk_to_an_all_in():
    s = new_hand([200, 200], button=0, rng=random.Random(2))
    s.hole[0] = C("3s 2h")                           # the weakest hand: 32.5% against a random hand
    apply(s, Action(Move.CALL))                      # small blind limps
    apply(s, Action(Move.RAISE, 200))                # big blind goes all-in
    # Calling 198 into 202 needs 49.5% equity: fold
    assert decide(s, FAST, random.Random(0)).move == Move.FOLD


def test_bets_the_nuts_on_the_river():
    s = new_hand([200, 200], button=0, rng=random.Random(3))
    apply(s, Action(Move.CALL))
    apply(s, Action(Move.CHECK))
    for _ in range(4):                               # check the flop and the turn
        apply(s, Action(Move.CHECK))
    assert s.street == Street.RIVER and s.to_act == 1
    s.hole[1], s.board = C("As Ks"), C("Qs Js Ts 2h 3d")   # a royal flush
    assert decide(s, FAST, random.Random(0)).move == Move.RAISE


def test_policy_beats_a_random_bot():
    rng = random.Random(1)
    results = []
    me = 0                                           # the policy sits in seat 0;
    for i in range(1000):                            # the button alternates, so positions alternate
        s = new_hand([200, 200], button=i % 2, rng=rng)
        while not is_terminal(s):
            a = decide(s, FAST, rng) if s.to_act == me else random_action(s, rng)
            apply(s, a)
        results.append(payoffs(s, [200, 200])[me] / 2)   # in big blinds
    n = len(results)
    mean = sum(results) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in results) / (n - 1))
    assert mean - 1.96 * sd / math.sqrt(n) > 0       # wins, with 95% confidence
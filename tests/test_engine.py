"""Tests for the engine. Run with:  python -m pytest -q

Write these before the engine: they fail until bot/engine.py is done, then they protect it.
"""
import random

import pytest

from bot.engine import (Action, Move, Street, apply, is_terminal, legal_actions, new_hand,
                        payoffs, total_chips)


def random_action(s, rng: random.Random) -> Action:
    """A random legal action: lets us play thousands of weird hands to hunt bugs."""
    la = legal_actions(s)
    options = []
    if la["fold"]:
        options.append(Action(Move.FOLD))
    if la["check"]:
        options.append(Action(Move.CHECK))
    if la["call"]:
        options.append(Action(Move.CALL))
    if la["min_raise_to"] is not None:
        options.append(Action(Move.RAISE, rng.randint(la["min_raise_to"], la["max_raise_to"])))
    return rng.choice(options)


def test_chips_are_conserved_and_zero_sum():
    rng = random.Random(0)
    for i in range(2000):
        start = [rng.randint(1, 400), rng.randint(1, 400)]
        s = new_hand(start.copy(), button=i % 2, rng=rng)
        while not is_terminal(s):
            assert total_chips(s) == sum(start)
            s = apply(s, random_action(s, rng))
        assert total_chips(s) == sum(start)
        assert sum(payoffs(s, start)) == 0


def test_blinds_and_first_to_act():
    s = new_hand([200, 200], button=0, rng=random.Random(1))
    assert s.bets == [1, 2]          # button posts the small blind
    assert s.to_act == 0             # and acts first preflop
    assert len(s.hole[0]) == len(s.hole[1]) == 2 and s.board == []


def test_min_raise():
    s = new_hand([200, 200], button=0, rng=random.Random(2))
    s = apply(s, Action(Move.RAISE, 6))          # raise to 6: increment of 4
    assert legal_actions(s)["min_raise_to"] == 10


def test_big_blind_option():
    s = new_hand([200, 200], button=0, rng=random.Random(3))
    s = apply(s, Action(Move.CALL))              # small blind just calls
    assert s.street == Street.PREFLOP and s.to_act == 1
    assert legal_actions(s)["check"]             # big blind may check or raise


def test_postflop_big_blind_acts_first():
    s = new_hand([200, 200], button=0, rng=random.Random(4))
    s = apply(s, Action(Move.CALL))
    s = apply(s, Action(Move.CHECK))
    assert s.street == Street.FLOP and len(s.board) == 3
    assert s.to_act == 1


def test_illegal_action_raises():
    s = new_hand([200, 200], button=0, rng=random.Random(5))
    with pytest.raises(ValueError):
        apply(s, Action(Move.CHECK))             # cannot check facing the big blind
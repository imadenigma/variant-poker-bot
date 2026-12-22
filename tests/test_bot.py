"""Tests for the complete bot (phase 4, last step). Run with:  python -m pytest -q"""
import random

import pytest

from bot.arena import SimpleBot, play_match
from bot.player import Bot
from bot.engine import Action, Move, Street, apply, is_terminal, legal_actions, new_hand
from bot.policy import PolicyParams, raise_to
from test_engine import random_action

FAST = PolicyParams(mc_samples=100)      # few Monte Carlo samples: keeps the tests quick


def play_hand(bot: Bot, villain, i: int) -> None:
    """One hand, bot in seat 0. apply() raises ValueError if anyone plays an illegal action."""
    s = new_hand([200, 200], button=i % 2, rng=random.Random(i))
    bot.start_hand()
    while not is_terminal(s):
        if s.to_act == bot.seat:
            a = bot.act(s)
        else:
            a = villain(s)
            bot.observe(s, a)            # before apply
        apply(s, a)


def test_bot_only_plays_legal_actions():
    rng = random.Random(0)
    bot = Bot(seat=0, params=FAST, rng=random.Random(1))
    for i in range(200):
        play_hand(bot, lambda s: random_action(s, rng), i)


def test_bot_learns_how_often_the_opponent_folds():
    rng = random.Random(0)

    def folder(s):                       # folds 70% of the time to a bet, never bets
        if legal_actions(s)["call"]:
            return Action(Move.FOLD if rng.random() < 0.7 else Move.CALL)
        return Action(Move.CHECK)

    bot = Bot(seat=0, params=FAST, rng=random.Random(1))
    for i in range(400):
        play_hand(bot, folder, i)
    assert bot.model.fold_rate(Street.PREFLOP) == pytest.approx(0.70, abs=0.08)


def test_range_is_reset_but_model_is_kept_between_hands():
    bot = Bot(seat=1, params=FAST, rng=random.Random(1))
    s = new_hand([200, 200], button=0, rng=random.Random(2))
    bot.observe(s, Action(Move.RAISE, 6))
    assert bot.villain_range is not None and bot.model.stats
    bot.start_hand()
    assert bot.villain_range is None     # new cards
    assert bot.model.stats               # same opponent


def test_bot_never_uses_the_opponents_cards():
    ranges, actions = [], []
    for swap in (False, True):
        s = new_hand([200, 200], button=0, rng=random.Random(3))
        if swap:
            s.hole[0] = [s.deck[0], s.deck[1]]          # different opponent cards
        bot = Bot(seat=1, params=FAST, rng=random.Random(1))
        bot.observe(s, Action(Move.RAISE, 6))
        apply(s, Action(Move.RAISE, 6))
        ranges.append(bot.villain_range)
        actions.append(bot.act(s))
    assert ranges[0] == ranges[1] and actions[0] == actions[1]


def test_bot_learns_at_showdown_that_a_maniac_bets_with_anything():
    def maniac(s, rng):                  # bets 60% of the time whatever the hand, never folds
        size = raise_to(s, 0.75)
        if size is not None and rng.random() < 0.6:
            return Action(Move.RAISE, size)
        return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)

    bot = Bot(seat=0, params=FAST, rng=random.Random(1))
    assert bot.model.honesty.mean == pytest.approx(0.8)
    play_match([bot, SimpleBot(maniac)], hands=300)
    assert bot.model.honesty.mean < 0.5


def test_bot_learns_nothing_from_cards_it_did_not_see():
    bot = Bot(seat=1, params=FAST, rng=random.Random(1))
    s = new_hand([200, 200], button=0, rng=random.Random(2))
    bot.start_hand()
    a = Action(Move.RAISE, 6)
    bot.observe(s, a)
    apply(s, a)
    apply(s, Action(Move.FOLD))          # we fold: their cards stay hidden
    before = bot.model.honesty.mean
    bot.end_hand(s)
    assert bot.model.honesty.mean == before
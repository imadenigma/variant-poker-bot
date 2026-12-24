"""Tests for the arena (phase 5). Run with:  python -m pytest -q

They use tiny bots whose results can be worked out by hand.
"""
import pytest

from bot.arena import *
from bot.engine import Action, Move, legal_actions


def call(s, rng):
    """Never folds, never bets."""
    return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)


def fold(s, rng):
    """Folds to any bet, otherwise checks."""
    return Action(Move.FOLD if legal_actions(s)["call"] else Move.CHECK)


def min_raise(s, rng):
    """Always raises the minimum."""
    return Action(Move.RAISE, legal_actions(s)["min_raise_to"])


def test_mirror_swaps_cards_and_position():
    seen = []

    def spy(s, rng):
        seen.append(([str(c) for c in s.hole[0]], [str(c) for c in s.hole[1]], s.button))
        return fold(s, rng)

    play_hand([SimpleBot(spy), SimpleBot(spy)], button=0, seed=7)
    play_hand([SimpleBot(spy), SimpleBot(spy)], button=0, seed=7, mirror=True)
    (a0, a1, button), (b0, b1, mirrored_button) = seen
    assert (b0, b1) == (a1, a0)
    assert mirrored_button == 1 - button


def test_identical_bots_cancel_exactly():
    r = play_match([SimpleBot(call), SimpleBot(call)], hands=200)
    assert r.bb100 == 0 and r.ci95 == 0 and not r.significant


def test_play_match_mirrors_the_position_too():
    # Both fold: the button always loses its small blind. With positions mirrored,
    # every pair is -1 +1 = 0, so there is no spread at all.
    r = play_match([SimpleBot(fold), SimpleBot(fold)], hands=200)
    assert r.bb100 == 0 and r.ci95 == 0


@pytest.mark.parametrize("mirror", [True, False])
def test_win_rate_of_a_match_worked_out_by_hand(mirror):
    # min_raise wins the big blind (2 chips) on the button and the small blind (1 chip)
    # otherwise: 1.5 chips per hand = 0.75 big blinds = 75 bb/100.
    r = play_match([SimpleBot(min_raise), SimpleBot(fold)], hands=200, mirror=mirror)
    assert r.bb100 == pytest.approx(75)
    assert r.hands == 200
    assert r.significant


def test_arena_plays_the_variant():
    def call(s, rng):
        return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)

    players = [SimpleBot(call), SimpleBot(call)]
    for seed in range(20):
        normal = play_hand(players, button=0, seed=seed)
        assert play_hand(players, button=0, seed=seed, variant=LowWins()) == -normal
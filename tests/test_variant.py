"""Tests for the rule variants (phase 6). Run with:  python -m pytest -q"""
import random

import eval7
import pytest

from bot.arena import SimpleBot, play_hand
from bot.engine import *
from bot.equity import ALL_COMBOS, equity_mc
from bot.opponent import strength_percentiles
from bot.variant import HOLDEM, LowWins
from bot.rules import HighLow

def check_down(seed: int, variant) -> int:
    """Both players call and check until showdown. Returns the chips won by seat 0."""
    s = new_hand([200, 200], button=0, rng=random.Random(seed), variant=variant)
    while not is_terminal(s):
        apply(s, Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK))
    return payoffs(s, [200, 200])[0]


def test_low_wins_reverses_every_showdown():
    normal = [check_down(seed, HOLDEM) for seed in range(50)]
    low = [check_down(seed, LowWins()) for seed in range(50)]
    assert low == [-x for x in normal]
    assert 2 in normal and -2 in normal              # both players win some of the hands


def test_equity_follows_the_rules():
    aces = [eval7.Card("As"), eval7.Card("Ah")]
    normal, _ = equity_mc(aces, n=1000, rng=random.Random(0))
    low, _ = equity_mc(aces, n=1000, rng=random.Random(0), variant=LowWins())
    assert normal > 0.8
    assert low == pytest.approx(1 - normal)          # same cards, opposite result


def test_hand_ranking_follows_the_rules():
    board = [eval7.Card(x) for x in ("Ah", "Kd", "9c")]
    live = [c for c in ALL_COMBOS if not set(c) & set(board)]
    aces = next(c for c in live if {str(x) for x in c} == {"As", "Ac"})
    assert strength_percentiles(live, board)[aces] > 0.99                # three aces: the best hand
    assert strength_percentiles(live, board, LowWins())[aces] < 0.01     # and now the worst


def test_arena_plays_the_variant():
    def call(s, rng):
        return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)

    players = [SimpleBot(call), SimpleBot(call)]
    for seed in range(20):
        normal = play_hand(players, button=0, seed=seed)
        assert play_hand(players, button=0, seed=seed, variant=LowWins()) == -normal

class PickWins(Variant):
    """A rule for the test: player 0 wins if their secret pick is "win"."""
    pick_before = "SHOWDOWN"

    def showdown(self, hand0, hand1, board, picks=None) -> float:
        return 1.0 if picks[0] == "win" else 0.0


@pytest.mark.parametrize("all_in", [False, True])
def test_hand_waits_for_the_secret_picks(all_in):
    for pick, result in (("win", 1), ("lose", -1)):
        s = new_hand([200, 200], button=0, rng=random.Random(1), variant=PickWins())
        if all_in:
            apply(s, Action(Move.RAISE, 200))
        while not s.waiting:
            apply(s, Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK))
        assert len(s.board) == 5 and not is_terminal(s)      # everything is dealt, but not over
        resolve(s, [pick, "lose"])
        assert is_terminal(s)
        assert payoffs(s, [200, 200])[0] == result * (200 if all_in else 2)

def test_arena_asks_for_the_picks():
    def call(s, rng):
        return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)

    players = [SimpleBot(call), SimpleBot(call)]
    for seed in range(20):
        normal = play_hand(players, button=0, seed=seed)
        assert play_hand(players, button=0, seed=seed, variant=HighLow()) == normal
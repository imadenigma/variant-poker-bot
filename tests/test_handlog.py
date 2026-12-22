"""Tests for the hand logger (phase 5, part 3). Run with:  python -m pytest -q"""
import random
import re

from bot.arena import SimpleBot, play_hand
from bot.engine import Action, Move, apply, new_hand
from bot.handlog import format_hand
from test_engine import random_action


def test_a_simple_hand_reads_correctly():
    s = new_hand([200, 200], button=0, rng=random.Random(1))
    apply(s, Action(Move.RAISE, 6))
    apply(s, Action(Move.FOLD))
    lines = format_hand(s, ("A", "B")).splitlines()
    assert lines[0].startswith("A: ") and lines[0].endswith("(button)")
    assert lines[2:] == ["Preflop, pot 3: A raises to 6, B folds", "A wins 2"]


def test_pots_and_results_match_the_engine():
    log = []
    bots = [SimpleBot(random_action, 1), SimpleBot(random_action, 2)]
    for i in range(1000):
        won = play_hand(bots, i % 2, seed=i, log=log)
        text = format_hand(log[-1])

        # Replay the same actions in the engine and read the pot at the start of each street
        s = new_hand([200, 200], button=i % 2, rng=random.Random(i))
        pots = {}
        for _, street, a in log[-1].history:
            pots.setdefault(street, s.pot + sum(s.bets))
            apply(s, a)
        assert [int(x) for x in re.findall(r"pot (\d+):", text)] == list(pots.values())
        assert text.endswith("Split pot" if won == 0 else
                             f"Player {0 if won > 0 else 1} wins {abs(won)}")

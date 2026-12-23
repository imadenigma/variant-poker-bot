"""Tests for the opponent model (phase 4 so far). Run with:  python -m pytest -q"""
import random

import eval7
import pytest

from bot.engine import Action, Move, Street, apply, is_terminal, new_hand
from bot.equity import ALL_COMBOS, hand_class
from bot.opponent import BetaStat, OpponentModel, strength_percentiles, update_range
from bot.policy import PolicyParams, bluff_freq, raise_to
from test_engine import random_action


def C(text: str) -> list[eval7.Card]:
    return [eval7.Card(x) for x in text.split()]


def combo(a: str, b: str) -> tuple:
    """The key used in ALL_COMBOS for these two cards, whatever their order."""
    x, y = eval7.Card(a), eval7.Card(b)
    return (x, y) if (x, y) in set(ALL_COMBOS) else (y, x)


def share(weights: dict, classes: set[str]) -> float:
    return sum(w for c, w in weights.items() if hand_class(*c) in classes) / sum(weights.values())


# ---------- BetaStat ----------

def test_beta_stat_matches_the_pdf_example():
    s = BetaStat.from_prior(0.70, strength=10)        # Example 2.18: prior Beta(7, 3)
    assert s.mean == pytest.approx(0.70)
    for i in range(50):
        s.update(i < 9)                               # 9 folds in 50
    assert s.mean == pytest.approx(16 / 60)
    for i in range(150):
        s.update(i < 27)                              # 36 folds in 200 in total
    assert s.mean == pytest.approx(43 / 210)


def test_prob_above_moves_with_the_data():
    break_even = 0.75 / 1.75                          # 3/4-pot bluff
    assert BetaStat.from_prior(0.70).prob_above(break_even) > 0.9
    caller = BetaStat.from_prior(0.70)
    for i in range(200):
        caller.update(i < 36)                         # folds 18%
    assert caller.prob_above(break_even) < 0.01


# ---------- OpponentModel ----------

def test_model_learns_a_random_bots_fold_rate():
    model = OpponentModel(seat=1)
    rng = random.Random(0)
    for i in range(2000):
        s = new_hand([200, 200], button=i % 2, rng=rng)
        while not is_terminal(s):
            a = random_action(s, rng)
            model.observe(s, a)
            apply(s, a)
    # Facing a bet preflop, the random bot picks fold, call or raise evenly: about 1/3
    assert model.fold_rate(Street.PREFLOP) == pytest.approx(1 / 3, abs=0.05)


def test_model_ignores_our_own_actions():
    model = OpponentModel(seat=1)
    s = new_hand([200, 200], button=0, rng=random.Random(1))
    model.observe(s, Action(Move.CALL))               # seat 0 acts: not the modelled player
    assert model.stats == {}

def test_model_learns_one_fold_rate_per_bet_size():
    model = OpponentModel(seat=0)
    for size, reply in ((2, Move.CALL), (60, Move.FOLD)):    # calls small bets, folds to huge ones
        for i in range(50):
            s = new_hand([200, 200], button=0, rng=random.Random(i))
            apply(s, Action(Move.CALL))
            apply(s, Action(Move.CHECK))                     # flop: the pot is 4, seat 1 bets first
            apply(s, Action(Move.RAISE, size))
            model.observe(s, Action(reply))
    assert model.stat("fold_to_bet", Street.FLOP, 0).mean < 0.10       # small bets
    assert model.stat("fold_to_bet", Street.FLOP, 3).mean > 0.90       # huge bets
    assert model.fold_rate(Street.FLOP) == pytest.approx(0.5, abs=0.01)   # all sizes together


# ---------- strength_percentiles ----------

def test_strength_percentiles_order_hands():
    board = C("Kh 7h 2c")
    live = [c for c in ALL_COMBOS if not set(c) & set(board)]
    pct = strength_percentiles(live, board)
    assert all(0.0 <= v <= 1.0 for v in pct.values())
    assert pct[combo("Ks", "Kd")] > pct[combo("As", "Kd")] > pct[combo("Qs", "Qd")] > pct[combo("4c", "3c")]


# ---------- update_range ----------

def fresh_range(hole: list[eval7.Card]) -> dict:
    return {c: (0.0 if set(c) & set(hole) else 1.0) for c in ALL_COMBOS}


def test_a_raise_narrows_the_range_to_strong_hands():
    s = new_hand([200, 200], button=0, rng=random.Random(4))
    hero = C("Qs Jd")
    weights = fresh_range(hero)
    honest = OpponentModel(seat=0, honesty=BetaStat(1000, 0.001))            # always bets honestly
    update_range(weights, s, Action(Move.RAISE, 6), honest, visible=hero)
    assert share(weights, {"AA", "KK", "QQ", "JJ", "AKs", "AKo"}) > 0.10     # from 0.028
    assert share(weights, {"32o", "42o", "72o"}) < 0.001
    assert sum(weights.values()) == pytest.approx(1.0)
    assert weights[combo("Qs", "Kd")] == 0.0          # blocked by our own Q♠


def test_a_raise_from_someone_who_bets_anything_tells_us_nothing():
    s = new_hand([200, 200], button=0, rng=random.Random(4))
    hero = C("Qs Jd")
    weights = fresh_range(hero)
    maniac = OpponentModel(seat=0, honesty=BetaStat(0.001, 1000))            # bets with anything
    before = share(weights, {"AA", "KK", "QQ"})
    update_range(weights, s, Action(Move.RAISE, 6), maniac, visible=hero)
    assert share(weights, {"AA", "KK", "QQ"}) == pytest.approx(before, rel=0.01)


@pytest.mark.parametrize("cards, more_honest", [("As Ah", True), ("7s 2d", False)])
def test_showdowns_change_how_much_we_trust_their_bets(cards, more_honest):
    model = OpponentModel(seat=0)
    before = model.honesty.mean
    s = new_hand([200, 200], button=0, rng=random.Random(4))
    model.observe(s, Action(Move.RAISE, 6))
    model.learn_from_showdown(C(cards))
    assert (model.honesty.mean > before) == more_honest
    assert model.bets_seen == []                      # ready for the next hand


def test_a_check_makes_the_range_weaker():
    s = new_hand([200, 200], button=0, rng=random.Random(5))
    apply(s, Action(Move.CALL))                       # small blind limps; big blind checks or bets
    hero = s.hole[0]
    weights = fresh_range(hero)
    before = share(weights, {"AA", "KK", "QQ"})
    update_range(weights, s, Action(Move.CHECK), OpponentModel(seat=1), visible=hero)
    assert share(weights, {"AA", "KK", "QQ"}) < before


# ---------- bluff_freq (exploit cap) ----------

def model_with_folds(folds: int, n: int) -> OpponentModel:
    m = OpponentModel(seat=0)
    for i in range(n):
        m.stat("fold_to_bet", Street.FLOP).update(i < folds)
    return m


def test_bluff_frequency_follows_the_fold_rate_but_is_capped():
    params = PolicyParams(bet_fraction=0.75)
    s = new_hand([200, 200], button=0, rng=random.Random(3))
    apply(s, Action(Move.CALL))
    apply(s, Action(Move.CHECK))                      # flop: break-even fold rate is 42.9%
    size = raise_to(s, params.bet_fraction)
    assert bluff_freq(s, size, params, None) == params.bluff_freq
    assert bluff_freq(s, size, params, model_with_folds(18, 100)) == 0.0                 # calls too much
    assert bluff_freq(s, size, params, model_with_folds(70, 100)) == params.max_bluff_freq  # folds too much
    assert bluff_freq(s, size, params, model_with_folds(4, 10)) == params.bluff_freq     # too little data
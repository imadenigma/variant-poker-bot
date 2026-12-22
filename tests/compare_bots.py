"""Does the opponent model help? Phase 3 bot vs phase 4 bot, against the same opponents.

Run from the project root:
    python -m tests.compare_bots          # 4,000 hands per matchup (a few minutes)
    python -m tests.compare_bots 500      # quicker, but noisier

Both bots get the same cards against each opponent, so the "change" column compares
them hand by hand. Every seed is fixed: the same code always prints the same table.
"""
from __future__ import annotations

import math
import random
import sys
import time
from multiprocessing import Pool

from bot.player import Bot
from bot.engine import Action, HandState, Move, apply, is_terminal, legal_actions, new_hand, payoffs
from bot.policy import PolicyParams, decide

PARAMS = PolicyParams(mc_samples=300)    # fewer Monte Carlo samples: much faster matches
STACK, BIG_BLIND = 200, 2


# ---------- opponents: each takes (state, rng) and returns an action ----------

def phase3_bot(s: HandState, rng: random.Random) -> Action:
    """The baseline policy: no opponent model, no range."""
    return decide(s, PARAMS, rng)


def folder(s: HandState, rng: random.Random) -> Action:
    """Folds 70% of the time to a bet, never bets."""
    if legal_actions(s)["call"]:
        return Action(Move.FOLD if rng.random() < 0.7 else Move.CALL)
    return Action(Move.CHECK)


def caller(s: HandState, rng: random.Random) -> Action:
    """Never folds, never bets."""
    return Action(Move.CALL if legal_actions(s)["call"] else Move.CHECK)


def random_bot(s: HandState, rng: random.Random) -> Action:
    """Any legal action, any legal raise size."""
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


OPPONENTS = {
    "Phase 3 bot": phase3_bot,
    "Folds 70% to bets": folder,
    "Always calls": caller,
    "Random actions": random_bot,
}


# ---------- matches ----------

def play_match(job: tuple[str, bool, int]) -> tuple[str, bool, list[float]]:
    """Play n hands in seat 0 (the button alternates). Returns big blinds won per hand."""
    name, with_model, n = job
    villain = OPPONENTS[name]
    rng, villain_rng = random.Random(9), random.Random(10)
    bot = Bot(seat=0, params=PARAMS, rng=rng)
    results = []
    for i in range(n):
        start = [STACK, STACK]
        s = new_hand(start, button=i % 2, rng=random.Random(1000 + i))   # same cards for both bots
        bot.start_hand()
        while not is_terminal(s):
            if s.to_act == 0:
                a = bot.act(s) if with_model else decide(s, PARAMS, rng)
            else:
                a = villain(s, villain_rng)
                if with_model:
                    bot.observe(s, a)                                    # before apply
            apply(s, a)
        results.append(payoffs(s, start)[0] / BIG_BLIND)
    return name, with_model, results


def mean_ci(x: list[float]) -> tuple[float, float]:
    """Mean and half-width of its 95% confidence interval: 1.96 * sd / sqrt(n)."""
    n = len(x)
    m = sum(x) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))
    return m, 1.96 * sd / math.sqrt(n)


def show(x: list[float]) -> str:
    m, ci = mean_ci(x)
    return f"{m:+.2f} ± {ci:.2f}"


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    jobs = [(name, with_model, n) for name in OPPONENTS for with_model in (True, False)
            if with_model or name != "Phase 3 bot"]          # phase 3 against itself: about 0
    start, results = time.time(), {}
    with Pool() as pool:                                     # one match per CPU core
        for name, with_model, x in pool.imap_unordered(play_match, jobs):
            results[name, with_model] = x
            print(f"  {len(results)}/{len(jobs)} matches done ({time.time() - start:.0f} s)", flush=True)

    print(f"\nBig blinds won per hand, {n} hands per matchup, 95% confidence intervals\n")
    print(f"{'Opponent':<19}{'Phase 3 bot':>16}{'New bot':>16}{'Change':>16}")
    for name in OPPONENTS:
        new, old = results[name, True], results.get((name, False))
        change = show([a - b for a, b in zip(new, old)]) if old else "-"
        print(f"{name:<19}{show(old) if old else '-':>16}{show(new):>16}{change:>16}")


if __name__ == "__main__":
    main()
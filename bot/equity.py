from __future__ import annotations

import itertools
import json
import math
import os
import random
import eval7

from bot.engine import RANKS, SUITS

FULL_DECK = [eval7.Card(r + s) for r in RANKS for s in SUITS]
ALL_COMBOS = list(itertools.combinations(FULL_DECK, 2))


def showdown_score(hero: list[eval7.Card], villain: list[eval7.Card], board: list[eval7.Card]) -> float:
    a = eval7.evaluate(hero + board)
    b = eval7.evaluate(villain + board)
    return 1.0 if a > b else 0.5 if a == b else 0.0

def equity_exact(hero: list[eval7.Card], villain: list[eval7.Card], board: list[eval7.Card]) -> float:
    board = list(board)
    used = set(hero) | set(villain) | set(board)
    deck = [c for c in FULL_DECK if c not in used]
    need = 5 - len(board)
    total , n = 0.0, 0
    for runout in itertools.combinations(deck, need):
        total += showdown_score(hero, villain, board + list(runout))
        n += 1
    return total / n

def sample_showdowns(hero: list[eval7.Card], board: list[eval7.Card], villain_range: dict | None = None, n: int = 2500, rng: random.Random | None = None) -> list[tuple[float, float]]:
    rng = rng or random.Random()
    board = list(board)
    seen = set(hero) | set(board)
    if villain_range is None:
        villain_range = {combo: 1.0 for combo in ALL_COMBOS}
    combos = [c for c, w in villain_range.items() if w > 0 and c[0] not in seen and c[1] not in seen]
    weights = [villain_range[c] for c in combos]
    deck = [c for c in FULL_DECK if c not in seen]
    need = 5 - len(board)
    samples = []
    for villain in rng.choices(combos, weights=weights, k=n):
        rest = [c for c in deck if c != villain[0] and c != villain[1]]
        runout = rng.sample(rest, need)
        samples.append((villain, showdown_score(hero, list(villain), board + runout)))
    return samples



def equity_mc(hero: list[eval7.Card], board: list[eval7.Card] = (), villain_range: dict | None = None, n: int = 2500, rng: random.Random | None = None) -> tuple[float, float]:
    samples = sample_showdowns(hero, board, villain_range, n, rng)
    eq = sum(score for _, score in samples) / n
    return eq, math.sqrt(eq * (1 - eq) / n)

def hand_class(c1: eval7.Card, c2: eval7.Card) -> str:
    r1, r2 = str(c1)[0], str(c2)[0]
    if RANKS.index(r1) < RANKS.index(r2):
        r1, r2 = r2, r1                        # higher rank first: 'AK', never 'KA'
    if r1 == r2:
        return r1 + r2
    suited = str(c1)[1] == str(c2)[1]
    return r1 + r2 + ("s" if suited else "o")

def build_preflop_table(path: str = "data/preflop_equity.json", n: int = 20000, seed: int = 42):
    rng = random.Random(seed)
    representative = {}
    for combo in ALL_COMBOS:
        representative.setdefault(hand_class(*combo), combo)
    table = {}
    for name, combo in representative.items():
        eq, _ = equity_mc(list(combo), [], None, n=n, rng=rng)
        table[name] = round(eq, 4)

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(table, f, indent=1, sort_keys=True)
    return table
#build_preflop_table()

PREFLOP_PATH = "data/preflop_equity.json"
_preflop_table: dict[str, float] | None = None

#print(PREFLOP_PATH)
def preflop_equity(c1: eval7.Card, c2: eval7.Card) -> float:
    global _preflop_table
    if _preflop_table is None:
        with open(PREFLOP_PATH) as f:
            _preflop_table = json.load(f)
    return _preflop_table[hand_class(c1, c2)]


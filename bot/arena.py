from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable

from bot.engine import Action, HandState, apply, is_terminal, new_hand, payoffs, resolve
from bot.variant import *

class SimpleBot:
    def __init__(self, choose: Callable[[HandState, random.Random], Action], seed: int = 0):
        self.choose = choose
        self.rng = random.Random(seed)
    def start_hand(self) -> None:
        pass
    def act(self, s: HandState) -> Action:
        return self.choose(s, self.rng)

    def pick(self, s: HandState):
        return s.variant.naive_pick

    def observe(self, s: HandState, a: Action) -> None:
        pass
    def end_hand(self, s: HandState) -> None:
        pass

def play_hand(players: list, button: int, seed: int = 0, mirror: bool = False, stack: int = 200, log: list | None = None, variant: Variant = HOLDEM) -> int:
    if mirror:
        button = 1 - button
    start = [stack, stack]
    s = new_hand(start, button, rng=random.Random(seed), variant=variant)
    if mirror:
        s.hole.reverse()
    for p in players:
        p.start_hand()
    while not is_terminal(s):
        if s.waiting:
            resolve(s, [p.pick(s) for p in players])
            continue
        actor = s.to_act
        a = players[actor].act(s)
        players[1-actor].observe(s, a)
        apply(s, a)
    for p in players:
        p.end_hand(s)
    if log is not None:
        log.append(s)
    return payoffs(s, start)[0]


@dataclass(frozen=True)
class MatchResult:
    bb100: float # average win rate
    ci95: float # half width of the 95% confidence interval
    hands: int

    @property
    def significant(self) -> bool:
        return abs(self.bb100) > self.ci95

    def __str__(self) -> str:
        verdict = "significant" if self.significant else "not significant"
        return f"{self.bb100:+.0f} ± {self.ci95:.0f} bb/100 over {self.hands} hands ({verdict})"

def play_match(players: list, hands: int = 2000, seed: int = 0, mirror: bool = True,
               stack:int = 200, big_blind: int = 2,variant: Variant = HOLDEM) -> MatchResult:
    samples = []
    if mirror:
        for i in range(hands // 2):
            a = play_hand(players, i % 2, seed + i, stack = stack, variant=variant)
            b = play_hand(players, i % 2, seed + i ,mirror=True , stack = stack, variant=variant)
            samples.append((a + b) / 2)
    else:
        for i in range(hands):
            samples.append(play_hand(players, i % 2, seed + i, stack = stack, variant=variant))
    n = len(samples)
    mean = sum(samples) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in samples) / (n - 1))
    to_bb10 = 100 / big_blind
    return MatchResult(mean * to_bb10, 1.96 * sd / math.sqrt(n) * to_bb10,
                       2 * n if mirror else n)

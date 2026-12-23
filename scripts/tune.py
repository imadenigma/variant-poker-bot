from __future__ import annotations

import argparse
import random
from dataclasses import replace
import math

from bot.arena import SimpleBot, play_hand
from bot.player import Bot
from bot.sparring import FAST, SPARRING
from dataclasses import replace
from multiprocessing import Pool

def pair_results(setting: str, value: float | None, opponent: str, hands: int, seed: int) -> list[float]:
    params = FAST if value is None else replace(FAST, **{setting: value})
    players = [Bot(0, params, random.Random(1)), SimpleBot(SPARRING[opponent], 2)]
    results = []
    for i in range(hands // 2):
        a = play_hand(players, i % 2, seed + i)
        b = play_hand(players, i % 2, seed + i, mirror=True)
        results.append((a+b) / 2 * 50)
    return results

def mean_ci(x: list[float]) -> tuple[float, float]:
    n = len(x)
    mean = sum(x) / n
    var = sum((z - mean) ** 2 for z in x) / (n-1)
    return mean, 1.96 * math.sqrt(var/n)

def paired_gain(new: list[float], old: list[float]) -> tuple[float, float]:
    return mean_ci([a - b for a, b in zip(new, old)])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("setting", default = 1.0)  # e.g. bet_fraction
    parser.add_argument("values", type=float, nargs="+", default=1.5)  # e.g. 1.0 1.5
    parser.add_argument("--hands", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=100_000)
    args = parser.parse_args()
    jobs = [(args.setting, value, opponent, args.hands, args.seed)
            for value in [None] + args.values for opponent in SPARRING]
    with Pool() as pool:  # one job per CPU core
        results = pool.starmap(pair_results, jobs, chunksize=1)
    table = {(job[1], job[2]): x for job, x in zip(jobs, results)}

    print(f"{args.setting}: gain in bb/100 over the default ({getattr(FAST, args.setting)})")
    for value in args.values:
        for opponent in SPARRING:
            gain, ci = paired_gain(table[value, opponent], table[None, opponent])
            verdict = "better" if gain > ci else "worse" if gain < -ci else "no clear difference"
            print(f"  {value:<6} vs {opponent:<9} {gain:+5.0f} ± {ci:<4.0f} {verdict}")


if __name__ == "__main__":
    main()
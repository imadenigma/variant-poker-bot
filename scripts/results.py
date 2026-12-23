import argparse
import math
import random
from dataclasses import replace
from multiprocessing import Pool

from bot.arena import SimpleBot, play_match
from bot.player import Bot
from bot.sparring import FAST, SPARRING

OPPONENTS = {
    "baseline": "Fixed strategy, does not learn",
    "caller": "Never folds, never bets",
    "folder": "Folds to 70% of bets",
    "maniac": "Bets or raises 60% of the time, never folds",
    "previous bot": "Learns too, but uses the old decision rule",
}


def one_match(name: str, hands: int, seed: int) -> tuple[float, float]:
    if name == "previous bot":
        villain = Bot(1, replace(FAST, use_ev=False), random.Random(2))
    else:
        villain = SimpleBot(SPARRING[name], seed= 2)
    result = play_match([Bot(0, FAST, random.Random(1)), villain], hands=hands, seed=seed)
    return result.bb100, result.ci95


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hands", type=int, default=2000)
    parser.add_argument("--matches", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2_000_000)      # cards never used for tuning
    args = parser.parse_args()

    k = args.matches
    jobs = [(name, args.hands, args.seed + 10_000 * i) for name in OPPONENTS for i in range(k)]
    with Pool() as pool:
        results = pool.starmap(one_match, jobs, chunksize=1)

    print(f"| Opponent | How it plays | bb/100 over {k * args.hands:,} hands |")
    print("|---|---|---|")
    for i, (name, style) in enumerate(OPPONENTS.items()):
        part = results[i * k:(i + 1) * k]                           # this opponent's matches
        mean = sum(m for m, _ in part) / k
        ci = math.sqrt(sum(c * c for _, c in part)) / k             # independent matches
        print(f"| {name} | {style} | {mean:+.0f} ± {ci:.0f} |")


if __name__ == "__main__":
    main()
import argparse
import math
import random
from dataclasses import replace
from multiprocessing import Pool

from bot.arena import play_match
from bot.player import Bot
from bot.sparring import FAST


def duel(setting: str, a: float, b: float, hands: int, seed: int) -> tuple[float, float]:
    players = [Bot(0, replace(FAST, **{setting: a}), random.Random(1)),
               Bot(1, replace(FAST, **{setting: b}), random.Random(2))]
    result = play_match(players, hands=hands, seed=seed)
    return result.bb100, result.ci95


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("setting")
    parser.add_argument("a", type=float)
    parser.add_argument("b", type=float)
    parser.add_argument("--hands", type=int, default=2000)
    parser.add_argument("--matches", type=int, default=4)
    parser.add_argument("--seed", type=int, default=500_000)
    args = parser.parse_args()

    jobs = [(args.setting, args.a, args.b, args.hands, args.seed + 10_000 * i)
            for i in range(args.matches)]              # different cards in every match
    with Pool() as pool:
        results = pool.starmap(duel, jobs)

    for mean, ci in results:
        print(f"  match: {mean:+5.0f} ± {ci:.0f}")
    mean = sum(m for m, _ in results) / len(results)
    ci = math.sqrt(sum(c * c for _, c in results)) / len(results)     # independent matches
    print(f"{args.setting} {args.a} vs {args.b}: {mean:+.0f} ± {ci:.0f} bb/100")


if __name__ == "__main__":
    main()
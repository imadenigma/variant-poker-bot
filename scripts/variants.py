import argparse
import math
import random
from dataclasses import replace
from multiprocessing import Pool

from bot.arena import play_match
from bot.engine import Action, HandState, Move
from bot.player import Bot
from bot.sparring import FAST
from bot.variant import HOLDEM
from bot.rules import VARIANTS
from bot.equity import FULL_DECK, preflop_equity

class UnawareBot(Bot):
    def act(self, s: HandState) -> Action:
        return super().act(replace(s, variant=HOLDEM))

    def observe(self, s: HandState, a: Action) -> None:
        super().observe(replace(s, variant=HOLDEM), a)

    def end_hand(self, s: HandState) -> None:
        super().end_hand(replace(s, variant=HOLDEM))

    def pick(self, s: HandState):
        return s.variant.naive_pick


def one_match(name: str, hands: int, seed: int) -> tuple[float, float]:
    players = [Bot(0, FAST, random.Random(1)), UnawareBot(1, FAST, random.Random(2))]
    result = play_match(players, hands=hands, seed=seed, variant=VARIANTS[name])
    return result.bb100, result.ci95

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=VARIANTS)
    parser.add_argument("--hands", type=int, default=1000)
    parser.add_argument("--matches", type=int, default=4)
    parser.add_argument("--seed", type=int, default=4_000_000)
    args = parser.parse_args()

    preflop_equity(*FULL_DECK[:2], VARIANTS[args.variant])
    jobs = [(args.variant, args.hands, args.seed + 10_000 * i) for i in range(args.matches)]
    with Pool() as pool:
        results = pool.starmap(one_match, jobs)

    for mean, ci in results:
        print(f"  match: {mean:+5.0f} ± {ci:.0f}")
    mean = sum(m for m, _ in results) / len(results)
    ci = math.sqrt(sum(c * c for _, c in results)) / len(results)     # independent matches
    print(f"{args.variant}, aware vs unaware: {mean:+.0f} ± {ci:.0f} bb/100")


if __name__ == "__main__":
    main()
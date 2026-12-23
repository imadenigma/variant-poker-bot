import argparse
import math
import random
from multiprocessing import Pool

from sqlalchemy.ext.asyncio import result

from bot.arena import SimpleBot, play_match
from bot.player import Bot
from bot.sparring import FAST, PHASE3, SPARRING


def one_match(name: str, hands: int, seed: int) -> tuple[float, float]:
    if name == "untuned bot":
        villain = Bot(1, PHASE3, random.Random(2))
    else:
        villain = SimpleBot(SPARRING[name], seed= 2)
    result = play_match([Bot(0, FAST, random.Random(1)), villain], hands=hands, seed=seed)
    return result.bb100, result.ci95
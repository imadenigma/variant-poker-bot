import eval7
import random

from enum import Enum, auto
from dataclasses import dataclass, field
from bot.variant import *

RANKS = "23456789TJQKA"
SUITS = "shdc"

class Street(Enum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3
    SHOWDOWN = 4

class Move(Enum):
    FOLD = auto()
    CHECK = auto()
    CALL = auto()
    RAISE = auto()


@dataclass(frozen=True)
class Action:
    move: Move
    amount: int = 0


@dataclass
class HandState:
    stacks: list[int]
    bets: list[int]
    pot: int
    hole: list[list[eval7.Card]]
    board: list[eval7.Card]
    deck: list[eval7.Card]
    button: int
    big_blind: int
    street: Street = Street.PREFLOP
    to_act: int = 0
    last_raise: int = 0
    acted: list[bool] = field(default_factory=lambda: [False, False])
    folded: int | None = None
    history: list[tuple[int, Street, Action]] = field(default_factory=list)
    variant: Variant = HOLDEM
    waiting: bool = False
    picks: list | None = None

def new_deck(rng: random.Random) -> list[eval7.Card]:
    cards = [eval7.Card(r + s) for r in RANKS for s in SUITS]
    rng.shuffle(cards)
    return cards


def new_hand(stacks: list[int], button: int, small_blind: int = 1, big_blind: int = 2, rng: random.Random | None = None,
             variant: Variant = HOLDEM) -> HandState:
    rng = rng or random.Random()
    stacks = list(stacks)
    deck = new_deck(rng)
    bets = [0, 0]
    for player, blind in ((button, small_blind), (1 - button, big_blind)):
        amount = min(blind, stacks[player])
        stacks[player] -= amount
        bets[player] = amount

    hole = [[deck.pop(), deck.pop()], [deck.pop(), deck.pop()]]
    s = HandState(stacks=stacks, bets=bets, pot = 0, hole=hole, board = [], deck = deck, button = button, big_blind = big_blind, street = Street.PREFLOP, to_act = button, last_raise = big_blind, variant = variant)

    if _street_over(s):
        _next_street(s)
    return s


def to_call(s: HandState):
    p = s.to_act
    owed = s.bets[1-p] - s.bets[p]
    return max(0, min(owed, s.stacks[p]))

def is_terminal(s: HandState) -> bool:
    return s.folded is not None or s.street == Street.SHOWDOWN

def legal_actions(s: HandState):
    p, opp = s.to_act, 1 - s.to_act
    call_amount = to_call(s)
    can_fold = call_amount > 0
    can_check = call_amount == 0
    max_raise_to = min(s.bets[p] + s.stacks[p], s.bets[opp] + s.stacks[opp])
    if max_raise_to <= s.bets[opp]:
        min_raise_to = max_raise_to = None
    else :
        min_raise_to = min(s.bets[opp] + s.last_raise, max_raise_to)
    return {
        "fold" : can_fold,
        "check": can_check,
        "call": call_amount,
        "min_raise_to": min_raise_to,
        "max_raise_to": max_raise_to,
    }

def apply(s: HandState, a: Action) -> HandState:
    if is_terminal(s):
        raise ValueError("the hand is already over")
    p = s.to_act
    la = legal_actions(s)

    legal = {
        Move.FOLD: la["fold"],
        Move.CHECK: la["check"],
        Move.CALL: la["call"] > 0,
        Move.RAISE: la["min_raise_to"] is not None and la["min_raise_to"] <= a.amount <= la["max_raise_to"],
    }[a.move]
    if not legal:
        raise ValueError(f"illegal action {a} for player {p}: try the following: {la}")
    s.history.append((p, s.street, a))
    if a.move == Move.FOLD:
        s.folded = p
        return s

    if a.move == Move.CALL:
        amount = la["call"]
        s.stacks[p] -= amount
        s.bets[p] += amount
    elif a.move == Move.RAISE:
        increment = a.amount - s.bets[1-p]
        s.stacks[p] -= a.amount - s.bets[p]
        s.bets[p] = a.amount
        if increment >= s.last_raise:
            s.last_raise = increment
        s.acted[1-p] = False

    s.acted[p] = True

    if _street_over(s):
        _next_street(s)
    else:
        s.to_act = 1-p

    return s


def _street_over(s: HandState) -> bool:

    def needs_to_act(p:int) -> bool:
        opp = 1-p
        if s.stacks[p] == 0:
            return False
        if s.bets[p] < s.bets[opp]:
            return True
        if s.stacks[opp] == 0:
            return False
        return not s.acted[p]

    return not (needs_to_act(0) or needs_to_act(1))


def _next_street(s: HandState):
    hi = 0 if s.bets[0] > s.bets[1] else 1
    excess = s.bets[hi] - s.bets[1 - hi]
    s.bets[hi] -= excess
    s.stacks[hi] += excess

    s.pot += sum(s.bets)
    s.bets = [0, 0]

    while True:
        s.street = Street(s.street.value + 1)
        if s.street == Street.FLOP:
            s.board += [s.deck.pop() for _ in range(3)]
        elif s.street in (Street.TURN, Street.RIVER):
            s.board.append(s.deck.pop())
        if s.street == Street.SHOWDOWN or min(s.stacks) > 0:
            break
    s.acted = [False, False]
    s.last_raise = s.big_blind
    s.to_act = 1-s.button



def _deal_streets(s: HandState, picked: bool = False) -> None:

    while True:
        street = Street(s.street.value + 1)
        if street.name == s.variant.pick_before and not picked:
            s.waiting = True
            return
        s.street = street
        if s.street == Street.FLOP:
            s.board += [s.deck.pop() for _ in range(3)]
        elif s.street in (Street.TURN, Street.RIVER):
            s.board.append(s.deck.pop())
        if s.street == Street.SHOWDOWN or min(s.stacks) > 0:
            break

    # Reset per-street bookkeeping; after the flop, the big blind acts first
    s.acted = [False, False]
    s.last_raise = s.big_blind
    s.to_act = 1 - s.button

def resolve(s: HandState, picks: list) -> None:
    """Both players made their secret pick (picks[0], picks[1]): apply it and continue."""
    s.picks = picks
    s.waiting = False
    s.variant.resolve(s)
    _deal_streets(s, picked=True)

def payoffs(s: HandState, start_stacks: list[int]) -> tuple[int, int]:
    if not is_terminal(s):
        raise ValueError("the hand is not over")
    final = list(s.stacks)
    pot = s.pot + sum(s.bets)

    if s.folded is not None:
        final[1-s.folded] += pot
    else:
        v0 = s.variant.strength(s.hole[0], s.board)
        v1 = s.variant.strength(s.hole[1], s.board)
        if v0 != v1:
            final[0 if v0 > v1 else 1] += pot
        else:
            half = pot // 2
            final[s.button] += half
            final[1 - s.button] += pot - half
    return final[0] - start_stacks[0], final[1] - start_stacks[1]



def total_chips(s: HandState) -> int:
    return sum(s.stacks) + sum(s.bets) + s.pot

























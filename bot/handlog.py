
from __future__ import annotations

from bot.engine import HandState, Move, Street, payoffs


def format_hand(s: HandState, names: tuple[str, str] = ("Player 0", "Player 1"),
                stack: int = 200, small_blind: int = 1) -> str:
    """The whole hand as text: cards, every action street by street, and the result."""
    cards = lambda cs: " ".join(str(c) for c in cs)
    lines = [f"{names[p]}: {cards(s.hole[p])}{'  (button)' if p == s.button else ''}"
             for p in (0, 1)]

    left = [stack, stack]                      # chips behind, recomputed while we replay
    bets = [0, 0]                              # chips bet on the current street

    def put(p: int, total: int) -> None:       # bring player p's street bet up to `total`
        amount = min(total - bets[p], left[p])
        left[p] -= amount
        bets[p] += amount

    put(s.button, small_blind)
    put(1 - s.button, s.big_blind)

    shown = {Street.PREFLOP: 0, Street.FLOP: 3, Street.TURN: 4, Street.RIVER: 5}
    for street, n_cards in shown.items():
        actions = [(p, a) for p, st, a in s.history if st == street]
        if not actions:
            continue                           # nobody could act: fold or all-in earlier
        if street != Street.PREFLOP:
            bets[:] = [0, 0]
        pot = 2 * stack - sum(left)
        words = []
        for p, a in actions:
            if a.move == Move.RAISE:
                word = f"bets {a.amount}" if bets == [0, 0] else f"raises to {a.amount}"
                put(p, a.amount)
            elif a.move == Move.CALL:
                before = left[p]
                put(p, bets[1 - p])
                word = f"calls {before - left[p]}"
            else:
                word = "checks" if a.move == Move.CHECK else "folds"
            if left[p] == 0 and a.move in (Move.RAISE, Move.CALL):
                word += " (all-in)"
            words.append(f"{names[p]} {word}")
        board = f" [{cards(s.board[:n_cards])}]" if n_cards else ""
        lines.append(f"{street.name.capitalize()}{board}, pot {pot}: " + ", ".join(words))

    won = payoffs(s, [stack, stack])[0]
    if s.folded is None:
        lines.append(f"Showdown [{cards(s.board)}]")
    lines.append("Split pot" if won == 0 else f"{names[0] if won > 0 else names[1]} wins {abs(won)}")
    return "\n".join(lines)
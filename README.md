# variant-poker-bot

A heads-up no-limit hold'em bot that learns its opponent during the match and adapts when the
rules change. Inspired by algorithmic poker competitions such as ETH's Monte Carlo Cup, where one
rule changes every round.

## Results

Win rate in big blinds per 100 hands, ± 95% confidence interval, over 10,000 hands per opponent.
Every deal is played twice with cards and seats swapped, on cards never used for tuning.

| Opponent | How it plays | bb/100 |
|---|---|---|
| baseline | Fixed strategy, does not learn | +463 ± 47 |
| caller | Never folds, never bets | +2421 ± 70 |
| folder | Folds to 70% of bets | +227 ± 29 |
| maniac | Bets or raises 60% of the time, never folds | +1927 ± 75 |
| previous bot | Learns too, but uses the old decision rule | +70 ± 30 |

**Changing the rules.** The bot plays a copy of itself that still thinks it is normal hold'em:

| Variant | Rule | bb/100 | Hands |
|---|---|---|---|
| low | The worst hand wins | +808 ± 103 | 4,000 |
| highlow | After the river, both players secretly pick high or low | +245 ± 75 | 2,000 |

## How it works

1. **Equity.** Monte Carlo simulation against the opponent's estimated range.
2. **Opponent range.** A weight on each of the 1,326 possible hands, updated with Bayes' rule
   after every action.
3. **Opponent model.** Beta posteriors for how often they fold, raise and bet, by street and bet
   size, plus how honest their bets turn out to be at showdown.
4. **Decision.** The expected value of folding, checking, calling and seven bet sizes; the best
   one is played:

   `EV(bet) = P(fold) × pot + P(call) × (equity when called × final pot − chips risked)`

5. **Variants.** Each rule is one small class (`bot/rules.py`) that says who wins the pot and
   which hands are good. The betting logic does not change.

In the high/low variant, the pot is split when the picks differ. The best pick is then "high"
exactly when P(we hold the better hand) > 1/2, whatever the opponent picks.

## Run it

```bash
pip install -r requirements.txt
python3 -m pytest -q
python3 -m scripts.results                        # the first table
python3 -m scripts.variants low                   # the second table
python3 -m scripts.variants highlow --hands 500
```

## Limitations

- The opponents are simple players or earlier versions of this bot, not strong external bots.
- The bot looks for the best answer to one opponent. It does not compute an equilibrium (no CFR).
- The expected values ignore later betting; a fixed safety margin makes up for part of it.
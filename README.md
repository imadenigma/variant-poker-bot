## Results

Win rate in big blinds per 100 hands, ± 95% confidence interval, over 10,000 hands per opponent.
Every deal is played twice with cards and positions swapped, on cards never used for tuning.

| Opponent | How it plays | bb/100 |
|---|---|---|
| baseline | Fixed strategy, does not learn | +463 ± 47 |
| caller | Never folds, never bets | +2421 ± 70 |
| folder | Folds to 70% of bets | +227 ± 29 |
| maniac | Bets or raises 60% of the time, never folds | +1927 ± 75 |
| previous bot | Learns too, but uses the old decision rule | +70 ± 30 |

The opponents are simple players or earlier versions of this bot, not strong external bots.

Reproduce: `python3 -m scripts.results`
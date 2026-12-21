# Team strength, markets and squads

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Dynamic franchise strength and external benchmark

**Decision: keep the existing forecasts.** Dynamic franchise strength beat
Elo on the earlier seasons, but lost to a constant 50/50 forecast by .00774
log loss (paired season bootstrap 95% interval +.00497 to +.01034). The
single-season market comparison does not establish a forecasting advantage.

| Pre-toss log loss | 2018-25 (528) | 2026 (73) | 2026 matched (71) |
| --- | ---: | ---: | ---: |
| 50/50 | .69315 | .69315 | .69315 |
| Elo | .71434 | .69346 | .69644 |
| Static Gaussian | .70018 | .70753 | .70606 |
| Dynamic, no auction adjustment | .70154 | .69310 | .69459 |
| Dynamic with auction adjustment | .70089 | .69329 | .69490 |
| Existing team regression | .69515 | .69157 | .69084 |
| Existing boosted trees | .69192 | .68402 | .68473 |
| Kalshi midpoint | unavailable | incomplete | .71038 |

`strength.py` uses a probit state-space model. Each team starts at zero
with standard deviation .24. Teams' latent strength difference plus unit
Gaussian noise decides the outcome. After a result, update both marginal
means and variances by conditioning on the winner; discard the resulting
cross-team covariance. Strength deviations halve every 365 days and the
variance moves back toward the starting variance. Entering the 2011, 2014,
2018, 2022 or 2025 season halves retention again. This is a fixed assumption,
not a measurement of roster turnover. Only prior completed results inform
these models; no lineups, prices, toss, home advantage or victory margins.
Static removes both decay and auction resets. The three existing model
controls come from the saved pre-toss files, aligned by ID, teams, date
and result. All 2026 results are exploratory.

### Market protocol

Source: [Kalshi historical market candles](https://docs.kalshi.com/api-reference/historical/get-historical-market-candlesticks),
series `KXIPLGAME`. Take the hourly YES bid and ask closes ending exactly
08:00 UTC (13:30 IST) on the match date, before scheduled afternoon and
evening games. This is not a closing line or an executable price. Require
both sides with positive bid, ask below 1, no crossed quotes and spread
at most .10. Normalize the first team's midpoint by the sum of the two.
Do not use final prices or settlement in the forecasts. Prices are for
evaluation only. The market may reflect news not in the model.

Exact date and team-pair matching excluded Chennai vs Gujarat on April 26
(duplicate markets) and the May 31 final (missing event). For 71 matched
games on 60 dates, dynamic minus market was -.01548; a 5,000-replicate
paired date bootstrap gave [-.03572, +.00627]. It does not account for
cross-date dependence or season-to-season variation. This is not an
estimate of the predictability ceiling. After scoring, the winner on all
71 settled market pairs agreed with Cricsheet.

### Commands

```sh
python strength_study.py --fixture example.json
python strength_study.py --out new-strength-run
python -m unittest
```

For a fresh replication in a clean copy without `strength-results/` and
`market-results/`, run these commands in order. Existing results are not
overwritten. `market_fetch.py` reuses the local `kalshi_ipl.json` catalog
and `quotes/` snapshots when present. The live archive may change. Check
provider terms before distributing any data.

```sh
python strength_study.py
python market_fetch.py
python market_study.py
python market_uncertainty.py
```

`strength-results/` contains predictions, scores and input hashes.
`market-results/` contains the matched tickers, timestamps, quotes, exclusions,
scores and audit hashes. A fixture prediction is for the first team listed.

## Pre-toss squad valuation

**Use the projected XI as an opening-game research aid, not a replacement
winner model.** The roster improved selection for the first game of a
season. Later on, simply repeating the last XI was slightly more accurate.
These splits are exploratory. Counts below are correct starters out of 11,
averaged over team appearances, not the probability of a perfect XI.

| Sample | Team appearances | Projected | Previous XI |
| --- | ---: | ---: | ---: |
| 2020-25 team openers | 56 | 7.84 | 5.34 |
| 2020-25 later games | 762 | 9.40 | 9.49 |
| 2026 team openers | 10 | 7.90 | 6.10 |
| 2026 later games | 136 | 9.18 | 9.29 |

Excluding two new franchises with no prior XI, the first comparison is
7.83 vs 5.54. Candidate pools contained 10.83 actual starters on average
in 2020-25 and 10.95 in 2026, counting additions observed in prior matches.

| Pre-toss winner log loss | 2020-25 (409) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Team rating and venue experience | .69580 | .69343 |
| Team + previous XI ratings | .69681 | .69190 |
| Team + projected XI ratings | .69656 | .69435 |
| Projected + depth, backup gaps and continuity | .69480 | .70215 |
| Frozen pre-toss trees (longer training history) | .69346 | .68402 |

Each new regression uses the same expanding history starting in 2018 and
is refit before each season. Full squad minus previous XI: -.00202 in
2020-25 (paired season bootstrap interval -.00420 to -.00011, only six
seasons), then +.01025 in 2026. The advantage did not generalize.

### Inputs and timing

Credit: [iplt20players.com](https://iplt20players.com/data) (2026), IPL
auction dataset 2018-2027, [version 1](https://doi.org/10.5281/zenodo.25362035),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local copies
of `players.csv` and `player_seasons.csv` have an `auction_` prefix.
Delivery and starting-XI histories come from [Cricsheet](https://cricsheet.org/).

The contract snapshot is retrospective, not a dated record of fitness,
withdrawals or availability. Use only preseason contract categories and
player identity, country and role, never price or full-season performance.
Ignore blank and replacement contract categories. Only after a prior game
finishes can its starters supplement that season's pool. Missing Cricsheet
IDs get distinct auction IDs, not name matches. Undocumented players are
conservatively counted as overseas. The archive lacks reliable captaincy
and injury timelines; no such effect is claimed.

Select 11 by maximizing decayed experience and recent starts, requiring
at least one keeper, five bowling options including all-rounders, and at
most four overseas players. Selection is a heuristic, not a probability.
`above_backup` compares each starter to the best same-group bench option
allowed by the overseas limit using 16 times mean batting residual plus
20 times mean bowling residual. No compatible backup gives null. This
is a proxy score, not a causal estimate of runs or wins. Depth uses
batting ranks 6-8 and the top five bowling rates. Continuity measures the
fraction of unique previous-season starters in the candidate pool.

### Run

```sh
python squad_study.py --fixture example.json
python squad_study.py --out squad-replay
```

Use `date`, `teams` and `venue` only; any toss or XI fields are ignored.
Optionally supply `"unavailable": {"Delhi Capitals": ["b17e2f24"]}` for
a manual KL Rahul absence scenario. Use canonical team names and exact
IDs. Only use seasons with loaded contracts and earlier training seasons.
The output XI is not a batting order. `probs.squad` refers to the first
team. Scored forecasts, projected XIs, metrics and hashes are saved in
`squad-results/`. The original winner pipeline is unchanged.

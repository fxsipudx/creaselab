# CreaseLab research notes

[Project overview and setup](README.md) | [Reproduction guide](REPRODUCE.md)

These are retrospective experiments, not a preregistered study. Output
paths below refer to local runs. Earlier experiments predate version
control; their manifests identify snapshots, not a complete code history.
The initial Git revision preserves the current implementation only.

**Interpretation after repeated evaluation.** The 2018-25 results are
development evidence across many correlated comparisons. Reported
intervals describe one comparison at a time; they do not adjust for
searching across models or reusing seasons. The scored 2026 season is
exploratory too. Neither period can independently confirm a new claim.
Synthetic recovery checks are not prospective power analyses. Further
winner-model selection on this archive is paused. A confirmatory study
needs a named primary model, comparator, forecast cutoff, metric and
stopping rule fixed before collecting timestamped predictions.

Research question: do phase-specific, opponent-adjusted player ratings beat
team-level forecasts before the first ball? **Not reliably in this sample.**

## Results

Natural log loss, lower is better. The primary comparison is adjusted vs team
after the toss. No model was tuned on 2026 scores.

| Post-toss model | 2018-25 (528) | 2026 (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Elo | .71434 | .69346 |
| Team, venue exposure and toss | .69415 | .68265 |
| Player ratings without contextual adjustment | .69533 | .68071 |
| Adjusted player ratings | .69525 | .68068 |
| Adjusted without exposure decay | .69336 | .68740 |
| Adjusted with probability shrinkage | .69526 | .68208 |
| Gradient boosted trees | .69527 | .68715 |

The adjusted model picked 270/528 and 42/73 winners respectively. In earlier
seasons its log loss minus 50/50 was +.00210 (paired season bootstrap 95%
interval -.00780 to +.01096). Only eight seasons underpin this interval.
The holdout improvement over the raw variant was only .00003. Do not infer
that the adjustment works from one season. Pre-toss trees achieved .69192
and .68402; their development interval vs 50/50 also crossed zero.

Generate `backtest/` and `holdout/` for predictions, hashes and metrics.
Each prediction is for the first listed team. The 2026 season has now been
scored: subsequent comparisons on it are exploratory, not fresh validation.

## Run from this directory

Use Python 3.11 and follow the setup instructions in the README first.

```sh
python -m unittest -v
python data.py players ipl_json.zip > players.csv
python forecast.py predict --fixture example.json
python forecast.py validate --out replay-development
python forecast.py holdout --out replay-holdout
python data.py download updated.zip
python forecast.py predict --archive updated.zip --fixture example.json
```

Use a new output directory for each run. The example replays a past fixture.
For a new prediction supply the date, exact venue and canonical team names.
Omit `xi`, `toss` and `decision` for pre-toss. For post-toss supply eleven
distinct starting IDs per side, toss winner and `bat` or `field`. Use only
announced starters. Check `unrated` for unknown IDs; they receive zero
prior strength. Predictions are conditional on a decided match.

## Source and timing

[Cricsheet](https://cricsheet.org/downloads/ipl_json.zip), JSON 1.3.0, 1,243
matches from 2008 through May 31, 2026. The original snapshot hash is in
the reproduction guide. The live URL changes; preserve the ZIP for exact replay.
Credit Cricsheet and check its current attribution and redistribution terms
before publishing. Coverage refers only to matches in the archive.

The archive is retrospective, not a timestamped feed. Starting XIs are proxies:
remove incoming match replacements (including Super Over substitutions),
discard scorecard order and require exactly eleven IDs. No substitute identity
or participation flag is passed to the model. Compare with archived toss
sheets before claiming live equivalence. Pre-toss uses the last starting XI.
Super Over winners count, but those deliveries do not update skills. Official
rain-adjusted winners count. Nine undecided records are unscored; their
observed play can update future ratings. Updates wait until after the last
match date, including for doubleheaders and overnight games.

## Method and limits

Fit coefficients and scaling on earlier seasons only. Update ratings daily.
For each delivery use total runs less five per bowler-credited wicket. Estimate
expected value from phase, venue, season, innings and wickets; adjust for
opponent skill and shrink separate batting and bowling residuals with 100
prior deliveries. Exposure halves annually. These are heuristic assumptions,
not posterior uncertainty estimates. The cumulative variant retains exposure
but uses the same evolving opponent estimates. For calibration, estimate
shrinkage toward 50/50 on earlier out-of-season forecasts from 2013 onward.

The core model does not use externally verified toss times, player styles,
market odds, weather or full Bayesian posterior sampling. The evidence does
not justify treating these probabilities as a proven commercial edge.
Next test: freeze the code, archive hash and primary model before the next
season. Timestamp every input and forecast before play, retain all misses,
then score against official results and identical-cutoff baselines.

## Rule-era simulation experiment

Use `forecast.py` for the original models. The experimental post-toss
simulator is separate because it **did not improve winner predictions**.
The current `simulate.py` also includes the subsequent chase experiment.

```sh
# Only for missing snapshots, reuse existing ZIPs for exact replication:
for key in ipl sma bbl psl cpl t20s_male; do
  test -f "${key}_json.zip" || python data.py download "${key}_json.zip" --league "$key"
done
python simulate.py --fixture example.json --draws 4096
python simulate.py --out new-experiment
```

The six [Cricsheet archives](https://cricsheet.org/downloads/) include IPL
(1,243), Syed Mushtaq Ali Trophy (828), Big Bash (668), PSL (357), CPL
(445) and men's T20 internationals (3,694). Only earlier completed games
can update each forecast. Cricsheet notes 166 withheld international matches
in this snapshot. Player identity uses registry IDs, not names.

### Rule assumptions

- Period 0 pools pre-2023 IPL. The [2023 Impact Player and 2024 two-bouncer
  changes](https://www.espncricinfo.com/story/ipl-2024-to-allow-two-bouncers-per-over-1413422)
  each start a new period. From 2023, substitute a league-average middle-order
  batter and a league-average fifth bowler in the second innings as proxies
  for opposing teams' possible substitutions. No actual changes are inputs.
- [2025 evening ball replacement](https://www.iplt20.com/news/article/updates-and-changes-following-ipl-captains-meeting)
  was optional for the side bowling second after over 10. The 2025+ period is
  a scoring-environment proxy, not an assertion that a replacement occurred.
  No ball-length, dew or ball-change observations are inferred. Review
  [official conditions](https://www.iplt20.com/playing-conditions) each year;
  dates beyond 2026 inherit the last period until updated.
- Rule periods also capture tactics, venue mix and roster changes. The
  experiment cannot attribute a change to any one rule.

### Method

`pooled` uses IPL-wide phase and innings frequencies. `era` shrinks period
frequencies toward that baseline with 1,500 pseudo-deliveries per cell and
adds the Impact proxy. `transfer` also uses non-IPL deliveries at 20% weight,
rescaled for competition scoring frequencies. Empirical Bayes player estimates
use Dirichlet posterior means with 160 IPL phase pseudo-deliveries, 540-day
exposure half-life, separate batting and bowling, and multiplicative relative
rates. These fixed weights are assumptions, not fitted league equivalences.

The simulator tracks strike, wickets, legal balls, four overs per bowler,
no consecutive overs from one bowler and chase completion. It estimates order
and five bowlers from prior workloads. Wickets are simplified to striker
dismissals, wides/no-balls to one extra, and tied simulations to half a win.
The original variants omit rain adjustments, free hits, target-driven aggression, venue effects and
uncertainty over lineups and parameters. At 4,096 draws per variant the
worst-case Monte Carlo standard error is about 0.78 percentage points,
not a measure of real forecast accuracy.

| Winner log loss | Pooled | Era | Transfer | 50/50 |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | .70997 | .71439 | .71424 | .69315 |
| 2026 (exploratory) | .71745 | .72494 | .73629 | .69315 |

First-innings mean absolute errors in runs, excluding method-adjusted
results and non-20-over schedules, compare the predicted mean to summed
delivery runs. Period labels are start years, not claims about causation.

| Seasons | n | Actual mean | Pooled MAE | Era MAE | Transfer MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-22 | 310 | 168.2 | 23.20 | 23.22 | 23.00 |
| 2023 | 71 | 183.0 | 28.14 | 25.62 | 25.39 |
| 2024 | 71 | 189.6 | 32.45 | 31.51 | 31.39 |
| 2025-26 | 142 | 193.0 | 31.72 | 29.59 | 29.73 |

## Chase pressure experiment

`simulate.py` also reports `chase`, a variation of `transfer` that reuses
its 4,096 first-innings scores and resimulates only the chase. Probabilities
are for `teams[0]`, not necessarily the chasing team. Reproduce with
`python simulate.py --out chase-replay`; saved results are in `chase-results/`.

Before every simulated second-innings delivery, recompute runs required per
six legal balls (thresholds 6, 8, 10, 12), wickets lost (0-2, 3-5, 6-8, 9)
and time window (starts at overs 0, 3, 6, 11, 15, 18). Multiply player and
era probabilities by the ratio of state to phase frequencies and normalize.
Estimate Dirichlet prior strength per phase from between-cell variation
after subtracting sampling noise, bounded to 30-2,000 pseudo-deliveries.
Empty cells give no adjustment. Fit only on earlier completed IPL chases
with a 20-over target and no revised result method. Actual targets appear
only in training after completion and in retrospective delivery scoring.

| Log loss (lower is better) | 2018-25 | 2026 exploratory |
| --- | ---: | ---: |
| Delivery, phase only | 1.58457 | 1.64796 |
| Delivery, chase state | 1.57547 | 1.63553 |
| Winner, transfer | .71424 | .73629 |
| Winner, chase | .70541 | .68819 |
| Winner, 50/50 | .69315 | .69315 |

Delivery diagnostics cover 60,852 and 8,206 deliveries and isolate the
population distributions, not the full simulator. For 528 development
matches, chase minus transfer winner log loss was -.00883 (paired season
bootstrap 95% interval -.01621 to -.00195). Against 50/50 it was **worse**
by .01226 (interval .00481 to .01832). Only eight seasons inform those
intervals. All 601 prior baseline probabilities reproduced exactly.
Keep this experimental; 2026 has already been inspected. Late chase cells
exclude teams that finished early and may reflect who is still batting
rather than a tactical response to pressure alone.

## Venue experiment: do not promote

Does the ground add information beyond the chase simulator? The tested
adjustment **worsened match-winner log loss in eight of nine seasons**;
only 2022 improved. All 601 original chase probabilities and first-innings
means reproduced exactly. The original forecasting commands are unchanged.

| Period | Matches | Chase loss | Venue loss | First innings MAE, chase / venue |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | 528 | .70541 | .71206 | 25.07 / 24.80 (520 matches) |
| 2026 exploratory | 73 | .68819 | .69441 | 30.38 / 30.42 (71 matches) |

The paired 2018-25 difference is +.00665 (95% season bootstrap interval
+.00331 to +.00963, eight seasons). Score MAE uses only matches with a
20-over chase target and no result method adjustment. Some shortened
matches still have 20 scheduled overs, so this subset differs from earlier
experiments. Winner loss includes all decided matches.

The adjustment uses IPL deliveries completed before match day. It estimates
ground-specific outcome frequencies by innings and phase, decays exposure
with a 730-day half-life and shrinks toward the contemporaneous IPL rate
with 900 prior deliveries per cell. Multiplying the era probabilities by
this local-to-league ratio retains the player and chase components. Unknown
grounds use the baseline. Four aliases link renamed grounds in Bengaluru,
Delhi, Pune and Mohali; distinct grounds in one city are not pooled.

Historical venue rates reflect the teams playing there as well as conditions.
This comparison does not establish that the pitch is irrelevant. A useful
follow-up would estimate venue effects on residuals after accounting for
team strength, rather than applying the raw ground averages twice through
player histories and venue rates.

Run `python venue_study.py --fixture example.json` or
`python venue_study.py --out venue-replay`. In `venue-results/`, `transfer`
means the unmodified **chase** control for this comparison; `venue` is the
experimental variant. Both probabilities refer to the first listed team.

## Batter-bowler matchup study: no reliable winner improvement

The experiment uses the original chase simulator, not the rejected venue
adjustment. `transfer` is the unchanged chase forecast, `style` adds batting
hand vs bowling category, and `pair` also adds directed head-to-head history.
`coin` is 50/50. Predictions refer to the first listed team.

| Winner log loss | Matches | Chase | Style | Style + pair |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | 528 | .705406 | .705898 | .705400 |
| 2026 exploratory | 73 | .688194 | .687060 | .688623 |

For 2018-25, style minus chase was +.00049 (paired season bootstrap 95%
interval -.00193 to +.00276). Pair minus style was -.00050 (-.00265 to
+.00148). Neither interval excludes zero. Both variants picked 45 of 73
winners in 2026 versus 43 for chase, but pair had worse probability loss
than chase. This season has been examined repeatedly and is not a new test.
All 601 control probabilities matched `chase-results/` exactly. At 4,096
draws, small differences can reflect Monte Carlo noise.

### Inputs and interpretation

[cricketdata player_meta](https://pkg.robjhyndman.com/cricketdata/reference/player_meta.html)
is a 24 March 2025 snapshot of ESPNCricinfo profiles. Match by Cricsheet ID,
never name. Only batting and bowling styles are used. The local CSV covers
782 of 809 roster IDs. It is not a historical profile feed, so earlier
forecasts assume static attributes and are retrospective. Verify source
terms before redistribution; the CSV is excluded from version control.

Across 144,671 non-Super-Over deliveries in evaluated matches, 140,502 had
both a known hand and an unambiguous bowling category. Right/left pace,
offbreak, legbreak, left orthodox and left wrist spin are separate. Missing
or mixed styles get no style adjustment. Only 16.6% of deliveries had 12+
prior balls from the same bowler to the same batter in that phase. These
are coverage diagnostics, not inputs based on actual future matchups.

For each phase, use only prior completed IPL games. Estimate the expected
outcome distribution from batter and bowler marginal frequencies smoothed
toward the population (160 deliveries each). Shrink joint frequencies
toward this independence estimate (900 deliveries for styles; 160 for
specific pairs, with style already included in the pair expectation).
Multiply simulated rates by the joint-to-expected ratio and renormalize.
These are fixed assumptions. Neutral substitute proxies get no adjustment.
Actual batting order, bowling allocations and selected substitutes are not
provided to the simulator. Matchup selection by captains may still confound
observed rates. A direct delivery-level comparison would distinguish poor
interaction estimates from poor forecasts of who faces whom.

### Reproduction

Use the six ZIPs listed above. If `player_meta.csv` is missing, fetch it
from `https://cran.r-universe.dev/cricketdata/data/player_meta/csv` and
compare SHA256 with `matchup-results/manifest.json`; the live file may change.

```sh
python matchup_study.py --fixture example.json
python matchup_study.py --out matchup-replay
python -m unittest
```

## Dynamic player profiles: stop at the delivery test

Can player tendencies predict how two players interact before their first
IPL meeting? The tested interactions **worsened** predictions. They were
not added to innings simulation or match forecasts.

Run `python delivery_study.py --out delivery-replay` with the IPL ZIP and
player metadata described above. `delivery-results/rows.json` contains
match-level counts and summed natural log losses. The `unseen` rows are
a subset of `all`; never add them together. `metrics.json` has weighted
averages, annual splits and paired intervals. These six-class delivery
losses are not comparable to binary winner losses or nine-class simulations.

| Delivery log loss | n | Ability | + style | + history | + interactions |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-25 first meetings | 55,013 | 1.404046 | 1.403739 | 1.403531 | 1.404402 |
| 2018-25 all | 127,655 | 1.374996 | 1.375004 | 1.375015 | 1.375800 |
| 2026 first meetings | 7,989 | 1.465623 | 1.464964 | 1.464768 | 1.466513 |
| 2026 all | 17,523 | 1.447395 | 1.447081 | 1.447323 | 1.448429 |

Primary test: first meetings in 2018-25. Interaction minus history was
+0.000871 (95% paired season bootstrap +0.000556 to +0.001113; 5,000
resamples, eight seasons). It was worse in seven of eight seasons. The
advance criterion required a negative interval against the best control.
2026 is exploratory. Secondary check: official style vs ability improved
first meetings by 0.000308, but not the aggregate. This small subgroup
result is exploratory, not evidence of better winner predictions.

### Design and limits

- First meeting means no earlier completed IPL match with this directed
  batter-bowler pair in any phase. All their deliveries in that match
  qualify. Same-day games cannot train each other. A first meeting can
  involve a debutant, who receives a zero profile. Exact-pair inputs are
  neutral for unseen pairs, but fitting with them on other matches can
  change the remaining coefficients.
- Condition on the actual batter, bowler, innings, phase and pre-ball wicket
  bucket. This is a diagnostic, not a pre-match forecast. Include regulation
  deliveries even in undecided matches. Outcomes: dot, 1/2/3/5 runs, four,
  six or more, dismissal, illegal extra. Dismissals take precedence.
- Profiles are separate for batting and bowling. Accumulate deviations from
  expected outcome frequencies by phase, innings/wickets, venue and season,
  subtracting the opposing player's prior phase residual. Role histories
  have a 540-day half-life, with 100 phase and 150 pooled pseudo-deliveries.
  These describe outcomes, not physical delivery characteristics.
- Fit standardized multinomial logistic models on the preceding six seasons,
  then evaluate the next season. Profiles update after completed matches.
  All models include individual profiles and context. Add log style factors,
  incremental pair factors and finally 36 products of the two pooled
  six-component profiles. This tests one interaction design, not whether
  every possible player representation fails. The same retrospective
  metadata caveat applies as in the matchup study.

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

## Direct innings forecasting

**Decision: do not replace the post-toss winner models.** A direct forecast
of first-innings runs avoided delivery simulation but barely improved score
error. The bigger improvement came from waiting until the target was known,
not from adding lineup features to the chase model.

```sh
python innings_study.py --fixture example.json
python innings_study.py --out innings-replay
python -m unittest
```

Supply a post-toss fixture with the two starting XIs. `first` names the
batting side. `normal` and `quantile` are **first listed team** winner
probabilities, before the first ball. `chase_curve` is instead the
**second batting team** win probability at hypothetical targets. For a
target T, use logistic(logit_at_par + slope * (T - 1 - par)). `q10grid`
contains first-innings score quantiles from 5% to 95% at ten-point steps.
`w1_probs` and `w2_probs` are distributions over wickets lost from 0 to
10, based on the 100 nearest historical fixtures. They are diagnostics,
not inputs to the win model. A successful chase ends early, so no
unobserved full-length second-innings total is treated as a label.

### Matched winner forecasts

| Log loss, lower is better | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Frozen post-toss trees (`transfer`) | .69527 | .68715 |
| Frozen adjusted player regression | .69525 | .68068 |
| Chase simulator | .70541 | .68819 |
| Gaussian score integration | .70989 | .68189 |
| Quantile score integration | .70831 | .67989 |

Relative to trees, development loss increased by .01462 for Gaussian
(paired season bootstrap 95% interval +.00158 to +.02951) and .01304 for
quantiles (-.00063 to +.02797). Do not select based on 2026 alone.

Player ratings and venue history update only after completion day. Refit
on prior seasons only. Score models predict deviations from the last 100
eligible first innings. The Gaussian model fits ridge regression for the
mean and squared errors from earlier-season forecasts for the variance.
The other fits ten boosted quantiles and sorts them to prevent crossing.
Integrate logistic chase probabilities over these scores using 41-point
Gaussian quadrature or ten equal-weight quantiles, respectively. Other
inputs include toss, scoring era, venue, Elo difference and phase-specific
batting and bowling strengths. Neither the realized target nor the
shortening indicator enters the pre-match forecast.

### Score and innings-break checks

Only decided matches with 20-over chase targets and no method adjustment
train the models or enter score diagnostics. All decided matches remain in
the primary winner evaluation. On the 520 eligible 2018-25 matches,
first-score MAE was 25.04 runs for Gaussian, 25.20 for the quantile median,
25.07 for rolling par and 25.07 for simulation. Nominal 90% intervals
covered 88.65% and 86.35% for Gaussian and quantile, respectively.

| Innings break only, log loss | 2018-25 (520) | 2026 (71) |
| --- | ---: | ---: |
| Actual first score minus rolling par | .57653 | .57452 |
| Same score plus full context | .58932 | .57329 |

On the earlier seasons, extra features increased loss by .01280 (95%
interval +.00125 to +.02419). The score-only model called 362/520 winners.
This is not pre-match accuracy. `target_check.py` fits the single-feature
control independently and reads saved chase coefficients for comparison.
For fresh replication run `python innings_study.py` followed by
`python target_check.py` in a copy without `innings-results/`. Both retain
existing outputs rather than overwriting them. In `target-check.json`,
`transfer` means the single-feature innings-break control.

## Do player effects travel between teams?

**No promotion.** Adding shared player identities to a franchise model
did not reliably improve pre-ball forecasts. This tests how much can be
learned from win/loss labels, not whether individual players matter.

Unlike [interaction-based T20 ratings](https://arxiv.org/abs/2209.06346),
this model fits the winner directly. Each match contributes one observation
with opposing signs for the two starting XIs. A regularized logistic model
jointly estimates league-specific team, toss and batting-order effects
and one shared coefficient per player. With L2 penalty C=1, feature scales
are .18 for teams, .10 for toss and batting first, .06 for players; these
are assumptions, not estimated variances. Match weight halves every 730
days. Refit on matches completed strictly before the forecast date.
Historical starting XIs are still scorecard proxies.

| Post-toss log loss | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Franchise, toss and batting order only | .69400 | .68837 |
| IPL-only player model (`domestic`) | .69557 | .68778 |
| Six competitions, shared players (`linked`) | .69534 | .69110 |
| Shuffled cross-league IDs | .69589 | .68778 |
| Existing post-toss trees | .69527 | .68715 |

The stated gate required lower paired loss than domestic, shuffled,
trees and coin with season-bootstrap intervals excluding zero. Linked
minus domestic was -.00023 [-.00116, +.00067]; linked minus shuffled
was -.00054 [-.00176, +.00052]. Linked lost to the franchise-only model
by .00135 [+.00015, +.00258]. A single fixed permutation (seed 42)
per fixture shuffles external IDs shared with past IPL or current starters,
including debutants. It preserves external teammate relationships; this
is a placebo, not a permutation significance test.

In 197 development fixtures at least one starter's last decided IPL
appearance was for a different franchise. Linked scored .69677 there,
versus .69668 domestic and .69640 shuffled. On average 21.47/22 starters
had previous external appearances. Twenty external decided matches
failed lineup checks (14 SMA, 6 internationals); none failed in the IPL.

### Synthetic recovery check

Separate diagnostic, not real scores: replace all outcomes on the real
schedule with draws from fixed independent normal player and league-team
effects (logit SD .06 and .18). Across 12 seeds with annual rather than
daily refitting and actual XIs at forecast time, linked beat domestic in
only 6 runs (mean difference -.00004). Knowing the generating probabilities
beat franchise-only by .01339 on average; linked recovered just .00064
against that control. The oracle also knows exact team effects. This small
simulation is not a power estimate, but shows why a negative result cannot
rule out real player effects. One match result provides little information
about which of 22 players contributed.

## Does the cost of a wicket improve player ratings?

**Decision: useful for remaining runs, not promoted for match winners.**
Following the first-innings approach in [Resource Estimation in T20
Cricket](https://www.sfu.ca/~tswartz/papers/perera.pdf), estimate remaining
runs, not a second-innings total censored by a successful chase. This is
a transition model, not a reproduction of that paper or an official DLS table.

Before each season, use earlier completed IPL first innings only. In each
over and wicket state, shrink mean runs and the joint frequencies of legal
deliveries and dismissals toward the same over's pooled rates (150 prior
deliveries). Solve backwards for expected remaining runs V(b,w), with
b legal balls left and w wickets lost. Account for illegal deliveries that
leave the state unchanged. Require nonnegative marginal values for extra
balls and wickets in hand. Zero balls or ten wickets ends the innings.

Delivery value is runs plus the change in V. These values sum to final
runs minus initial V. To isolate the original five-run assumption, only
change the penalty for bowler-credited wickets in player ratings:
V(b',w) - V(b',w+1), where b' is balls left after that delivery. This
is not the causal effect of removing a specific batter. Run outs change
the state but do not give bowlers wicket credit. A second control uses
the same season's table averaged over prior delivery states. Chases,
nonstandard innings and 2008-09 warmup retain five. Prices only update
subsequent ratings after completion, never the current forecast.

1,200 first innings qualified through 2026, including two matches without
a winner. Require a 20-over chase target, no adjusted method and a first
innings ending on 120 legal balls or ten wickets. Three nominally full
records failed the last check (335987, 419155, 501202).

### Remaining runs

Forecast from the first delivery state at each checkpoint. Compare a
training mean, a five-run penalty per wicket and the learned curve. The
latter two are centered to the same prior mean at each checkpoint. Count
only innings reaching the checkpoint. Errors are RMSE in runs.

| 2018-25 | n | Mean | Five | Learned | Learned minus five, 95% interval |
| --- | ---: | ---: | ---: | ---: | --- |
| 6 overs | 521 | 28.46 | 27.22 | 27.04 | -0.45 to +0.09 |
| 10 overs | 521 | 23.96 | 22.28 | 22.12 | -0.31 to -0.02 |
| 15 overs | 520 | 15.82 | 14.67 | 14.28 | -0.52 to -0.26 |

Paired bootstrap over eight seasons, 5,000 draws, seed 42. Checkpoints
are correlated and intervals are not adjusted for multiple comparisons.
The 15-over comparison favored learned values in all eight seasons.
Exploratory 2026 (71 innings): 14.64 vs 14.91 at 15 overs.

### Post-toss winner log loss

| Model | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Existing player regression, five | .69525 | .68068 |
| Learned annual constant | .69540 | .68055 |
| State-dependent penalty | .69452 | .68123 |

Learned minus five: -.00073 (paired season 95% interval -.00162 to
+.00020). Learned minus annual constant: -.00088 [-.00208, +.00044].
Neither comparison establishes a winner improvement. All 601 control
probabilities reproduce the earlier adjusted model within 1e-10.

### Synthetic skill recovery

For each of 20 seeds, simulate 600 innings with known run and wicket
probabilities. Give 100 synthetic batters different boundary and dismissal
rates and the same 400 sampled states. Compare centered average values to
the analytical expected skill differences. Mean RMSE in runs per ball:
fixed .09261, annual constant .07506, dynamic .07631, exact state prices
.08049. Even true marginal costs introduce sampling noise when averaged
over rare dismissals. This checks the valuation component, not the whole
player or winner pipeline. It does not establish a dynamic advantage
over a learned constant. No win-probability-added claim follows.

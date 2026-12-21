# Simulation, chases and venues

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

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
